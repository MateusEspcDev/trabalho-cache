from __future__ import annotations

import argparse
import random
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


# Codigos das politicas de escrita aceitos pela linha de comando.
ESCRITA_DIRETA = 0
ESCRITA_POSTERGADA = 1
LRU = "LRU"
ALEATORIA = "ALEATORIA"
ENDERECO_MAXIMO_32_BITS = 0xFFFFFFFF


def eh_potencia_de_dois(valor: int) -> bool:
    return valor > 0 and (valor & (valor - 1)) == 0


def remover_acentos(texto: str) -> str:
    texto_normalizado = unicodedata.normalize("NFD", texto)
    return "".join(
        caractere
        for caractere in texto_normalizado
        if unicodedata.category(caractere) != "Mn"
    )


def normalizar_politica_substituicao(politica: str) -> str:
    return remover_acentos(politica.strip()).upper()


@dataclass
class ConfiguracaoCache:
    arquivo_entrada: Path
    politica_escrita: int
    tamanho_bloco: int
    numero_linhas: int
    associatividade: int
    tempo_hit: int
    politica_substituicao: str
    tempo_leitura_mp: int
    tempo_escrita_mp: int
    semente_aleatoria: int = 42

    def __post_init__(self) -> None:
        self.arquivo_entrada = Path(self.arquivo_entrada)
        self.politica_substituicao = normalizar_politica_substituicao(
            self.politica_substituicao
        )
        self.validar()

    @property
    def numero_conjuntos(self) -> int:
        return self.numero_linhas // self.associatividade

    @property
    def tamanho_total_cache(self) -> int:
        return self.numero_linhas * self.tamanho_bloco

    @property
    def nome_politica_escrita(self) -> str:
        if self.politica_escrita == ESCRITA_DIRETA:
            return "write-through"
        return "write-back"

    def validar(self) -> None:
        if not self.arquivo_entrada.exists():
            raise ValueError(
                f"Arquivo de entrada nao encontrado: {self.arquivo_entrada}"
            )

        if not self.arquivo_entrada.is_file():
            raise ValueError(
                f"O caminho informado nao e um arquivo: {self.arquivo_entrada}"
            )

        if self.politica_escrita not in {ESCRITA_DIRETA, ESCRITA_POSTERGADA}:
            raise ValueError(
                "Politica de escrita deve ser 0 (write-through) ou 1 (write-back)."
            )

        if not eh_potencia_de_dois(self.tamanho_bloco):
            raise ValueError("Tamanho do bloco deve ser potencia de 2 e maior que zero.")

        if not eh_potencia_de_dois(self.numero_linhas):
            raise ValueError("Numero de linhas deve ser potencia de 2 e maior que zero.")

        if not eh_potencia_de_dois(self.associatividade):
            raise ValueError(
                "Associatividade deve ser potencia de 2 e maior ou igual a 1."
            )

        if self.associatividade > self.numero_linhas:
            raise ValueError(
                "Associatividade deve ser menor ou igual ao numero de linhas."
            )

        if self.numero_linhas % self.associatividade != 0:
            raise ValueError(
                "Numero de linhas deve ser divisivel pela associatividade."
            )

        if self.tempo_hit <= 0:
            raise ValueError("Tempo de hit deve ser positivo.")

        if self.tempo_leitura_mp <= 0:
            raise ValueError(
                "Tempo de leitura da memoria principal deve ser positivo."
            )

        if self.tempo_escrita_mp <= 0:
            raise ValueError(
                "Tempo de escrita da memoria principal deve ser positivo."
            )

        if self.politica_substituicao not in {LRU, ALEATORIA}:
            raise ValueError("Politica de substituicao deve ser LRU ou ALEATORIA.")


@dataclass
class LinhaCache:
    valida: bool = False
    rotulo: int | None = None
    suja: bool = False
    ultimo_uso: int = 0


@dataclass
class EstatisticasCache:
    total_acessos: int = 0
    total_leituras: int = 0
    total_escritas: int = 0
    acertos_leitura: int = 0
    acertos_escrita: int = 0
    falhas_leitura: int = 0
    falhas_escrita: int = 0
    leituras_mp: int = 0
    escritas_mp: int = 0
    tempo_total: float = 0.0

    @property
    def total_acertos(self) -> int:
        return self.acertos_leitura + self.acertos_escrita

    @property
    def total_falhas(self) -> int:
        return self.falhas_leitura + self.falhas_escrita

    @property
    def total_acessos_mp(self) -> int:
        return self.leituras_mp + self.escritas_mp

    @property
    def taxa_acerto_leitura(self) -> float:
        if self.total_leituras == 0:
            return 0.0
        return (self.acertos_leitura / self.total_leituras) * 100.0

    @property
    def taxa_acerto_escrita(self) -> float:
        if self.total_escritas == 0:
            return 0.0
        return (self.acertos_escrita / self.total_escritas) * 100.0

    @property
    def taxa_acerto_global(self) -> float:
        if self.total_acessos == 0:
            return 0.0
        return (self.total_acertos / self.total_acessos) * 100.0

    @property
    def tempo_medio_acesso(self) -> float:
        if self.total_acessos == 0:
            return 0.0
        return self.tempo_total / self.total_acessos


class SimuladorCache:
    def __init__(self, configuracao: ConfiguracaoCache) -> None:
        self.configuracao = configuracao
        self.estatisticas = EstatisticasCache()
        self.cache: list[list[LinhaCache]] = [
            [LinhaCache() for _ in range(configuracao.associatividade)]
            for _ in range(configuracao.numero_conjuntos)
        ]
        self.contador_uso = 0
        self.gerador_aleatorio = random.Random(configuracao.semente_aleatoria)

    def executar(self) -> None:
        for endereco, operacao in self.ler_arquivo_entrada():
            self.acessar(endereco, operacao)
        self.atualizar_linhas_sujas()

    def ler_arquivo_entrada(self) -> Iterable[tuple[int, str]]:
        with self.configuracao.arquivo_entrada.open(
            "r", encoding="utf-8"
        ) as arquivo_entrada:
            for numero_linha, linha_bruta in enumerate(arquivo_entrada, start=1):
                linha = linha_bruta.strip()
                if not linha:
                    continue

                partes = linha.split()
                if len(partes) != 2:
                    raise ValueError(
                        f"Linha {numero_linha}: informe endereco hexadecimal e operacao."
                    )

                texto_endereco, texto_operacao = partes
                try:
                    endereco = int(texto_endereco, 16)
                except ValueError as erro:
                    raise ValueError(
                        f"Linha {numero_linha}: endereco hexadecimal invalido: "
                        f"{texto_endereco}"
                    ) from erro

                if endereco < 0 or endereco > ENDERECO_MAXIMO_32_BITS:
                    raise ValueError(
                        f"Linha {numero_linha}: endereco fora do intervalo de 32 bits."
                    )

                operacao = texto_operacao.upper()
                if operacao not in {"R", "W"}:
                    raise ValueError(
                        f"Linha {numero_linha}: operacao deve ser R ou W."
                    )

                yield endereco, operacao

    def acessar(self, endereco: int, operacao: str) -> None:
        _numero_bloco, indice_conjunto, rotulo = self.decodificar_endereco(endereco)
        self.estatisticas.total_acessos += 1

        if operacao == "R":
            self.estatisticas.total_leituras += 1
            self.processar_leitura(indice_conjunto, rotulo)
        elif operacao == "W":
            self.estatisticas.total_escritas += 1
            self.processar_escrita(indice_conjunto, rotulo)
        else:
            raise ValueError(f"Operacao invalida: {operacao}")

    def decodificar_endereco(self, endereco: int) -> tuple[int, int, int]:
        numero_bloco = endereco // self.configuracao.tamanho_bloco
        indice_conjunto = numero_bloco % self.configuracao.numero_conjuntos
        rotulo = numero_bloco // self.configuracao.numero_conjuntos
        return numero_bloco, indice_conjunto, rotulo

    def buscar_linha(self, indice_conjunto: int, rotulo: int) -> LinhaCache | None:
        for linha in self.cache[indice_conjunto]:
            if linha.valida and linha.rotulo == rotulo:
                return linha
        return None

    def processar_leitura(self, indice_conjunto: int, rotulo: int) -> None:
        self.estatisticas.tempo_total += self.configuracao.tempo_hit
        linha = self.buscar_linha(indice_conjunto, rotulo)

        if linha is not None:
            self.estatisticas.acertos_leitura += 1
            self.atualizar_lru(linha)
            return

        self.estatisticas.falhas_leitura += 1
        self.estatisticas.leituras_mp += 1
        self.estatisticas.tempo_total += self.configuracao.tempo_leitura_mp
        self.substituir_linha(indice_conjunto, rotulo, suja=False)

    def processar_escrita(self, indice_conjunto: int, rotulo: int) -> None:
        self.estatisticas.tempo_total += self.configuracao.tempo_hit
        linha = self.buscar_linha(indice_conjunto, rotulo)

        if self.configuracao.politica_escrita == ESCRITA_DIRETA:
            self.processar_escrita_direta(linha)
            return

        self.processar_escrita_postergada(indice_conjunto, rotulo, linha)

    def processar_escrita_direta(self, linha: LinhaCache | None) -> None:
        # Write-through usa write-non-allocate em caso de falha.
        if linha is not None:
            self.estatisticas.acertos_escrita += 1
            linha.suja = False
            self.atualizar_lru(linha)
        else:
            self.estatisticas.falhas_escrita += 1

        self.estatisticas.escritas_mp += 1
        self.estatisticas.tempo_total += self.configuracao.tempo_escrita_mp

    def processar_escrita_postergada(
        self, indice_conjunto: int, rotulo: int, linha: LinhaCache | None
    ) -> None:
        # Write-back usa write-allocate e marca a linha alterada como suja.
        if linha is not None:
            self.estatisticas.acertos_escrita += 1
            linha.suja = True
            self.atualizar_lru(linha)
            return

        self.estatisticas.falhas_escrita += 1
        self.estatisticas.leituras_mp += 1
        self.estatisticas.tempo_total += self.configuracao.tempo_leitura_mp
        self.substituir_linha(indice_conjunto, rotulo, suja=True)

    def escolher_vitima(self, indice_conjunto: int) -> LinhaCache:
        conjunto_cache = self.cache[indice_conjunto]

        for linha in conjunto_cache:
            if not linha.valida:
                return linha

        if self.configuracao.politica_substituicao == LRU:
            return min(conjunto_cache, key=lambda linha: linha.ultimo_uso)

        return self.gerador_aleatorio.choice(conjunto_cache)

    def substituir_linha(
        self, indice_conjunto: int, rotulo: int, suja: bool
    ) -> None:
        vitima = self.escolher_vitima(indice_conjunto)

        if vitima.valida and vitima.suja:
            self.estatisticas.escritas_mp += 1
            self.estatisticas.tempo_total += self.configuracao.tempo_escrita_mp

        vitima.valida = True
        vitima.rotulo = rotulo
        vitima.suja = suja
        self.atualizar_lru(vitima)

    def atualizar_lru(self, linha: LinhaCache) -> None:
        self.contador_uso += 1
        linha.ultimo_uso = self.contador_uso

    def atualizar_linhas_sujas(self) -> None:
        if self.configuracao.politica_escrita != ESCRITA_POSTERGADA:
            return

        # Flush final: grava na memoria principal todas as linhas ainda sujas.
        for conjunto_cache in self.cache:
            for linha in conjunto_cache:
                if linha.valida and linha.suja:
                    self.estatisticas.escritas_mp += 1
                    self.estatisticas.tempo_total += self.configuracao.tempo_escrita_mp
                    linha.suja = False

    def calcular_tempo_medio_pela_formula(self) -> float:
        if self.estatisticas.total_acessos == 0:
            return 0.0

        taxa_acerto = (
            self.estatisticas.total_acertos / self.estatisticas.total_acessos
        )
        taxa_falha = 1.0 - taxa_acerto
        return (
            self.configuracao.tempo_hit
            + taxa_falha * self.configuracao.tempo_leitura_mp
        )

    def imprimir_resultados(self) -> None:
        estatisticas = self.estatisticas
        configuracao = self.configuracao

        print("--- RESULTADOS DA SIMULACAO ---")
        print("Parametros usados:")
        print(f"Arquivo de entrada: {configuracao.arquivo_entrada}")
        print(f"Politica de escrita: {configuracao.nome_politica_escrita}")
        print(f"Tamanho do bloco: {configuracao.tamanho_bloco} bytes")
        print(f"Numero de linhas: {configuracao.numero_linhas}")
        print(f"Tamanho total da cache: {configuracao.tamanho_total_cache} bytes")
        print(f"Associatividade: {configuracao.associatividade}")
        print(f"Numero de conjuntos: {configuracao.numero_conjuntos}")
        print(f"Tempo de hit: {configuracao.tempo_hit} ns")
        print(f"Politica de substituicao: {configuracao.politica_substituicao}")
        print(
            "Tempo de leitura da memoria principal: "
            f"{configuracao.tempo_leitura_mp} ns"
        )
        print(
            "Tempo de escrita da memoria principal: "
            f"{configuracao.tempo_escrita_mp} ns"
        )
        print()
        print("Totais:")
        print(f"Total de enderecos processados: {estatisticas.total_acessos}")
        print(f"Total de leituras: {estatisticas.total_leituras}")
        print(f"Total de escritas: {estatisticas.total_escritas}")
        print(
            "Soma total de leituras e escritas: "
            f"{estatisticas.total_leituras + estatisticas.total_escritas}"
        )
        print()
        print("Memoria principal:")
        print(
            "Total de leituras na memoria principal: "
            f"{estatisticas.leituras_mp}"
        )
        print(
            "Total de escritas na memoria principal: "
            f"{estatisticas.escritas_mp}"
        )
        print(
            "Total geral de acessos a memoria principal: "
            f"{estatisticas.total_acessos_mp}"
        )
        print()
        print("Taxas de acerto:")
        print(
            "Taxa de acerto de leitura: "
            f"{estatisticas.taxa_acerto_leitura:.4f}% "
            f"({estatisticas.acertos_leitura} hits)"
        )
        print(
            "Taxa de acerto de escrita: "
            f"{estatisticas.taxa_acerto_escrita:.4f}% "
            f"({estatisticas.acertos_escrita} hits)"
        )
        print(
            "Taxa de acerto global: "
            f"{estatisticas.taxa_acerto_global:.4f}% "
            f"({estatisticas.total_acertos} hits)"
        )
        print()
        print("Tempo:")
        print(f"Tempo total acumulado: {estatisticas.tempo_total:.4f} ns")
        print(
            "Tempo medio de acesso: "
            f"{self.calcular_tempo_medio_pela_formula():.4f} ns"
        )


def construir_analisador() -> argparse.ArgumentParser:
    analisador = argparse.ArgumentParser(
        description="Simulador de memoria cache associativa por conjunto."
    )
    analisador.add_argument(
        "arquivo_entrada", type=Path, help="Arquivo com acessos a memoria."
    )
    analisador.add_argument(
        "politica_escrita",
        type=int,
        help="Politica de escrita: 0 para write-through, 1 para write-back.",
    )
    analisador.add_argument(
        "tamanho_bloco", type=int, help="Tamanho do bloco em bytes."
    )
    analisador.add_argument(
        "numero_linhas", type=int, help="Numero total de linhas da cache."
    )
    analisador.add_argument(
        "associatividade", type=int, help="Numero de linhas por conjunto."
    )
    analisador.add_argument(
        "tempo_hit", type=int, help="Tempo de acesso em caso de hit."
    )
    analisador.add_argument(
        "politica_substituicao", help="Politica de substituicao: LRU ou ALEATORIA."
    )
    analisador.add_argument(
        "tempo_leitura_mp",
        type=int,
        help="Tempo de leitura da memoria principal.",
    )
    analisador.add_argument(
        "tempo_escrita_mp",
        type=int,
        help="Tempo de escrita da memoria principal.",
    )
    analisador.add_argument(
        "--seed",
        dest="semente_aleatoria",
        type=int,
        default=42,
        help="Semente da politica aleatoria. Padrao: 42.",
    )
    return analisador


def principal(argumentos_linha_comando: list[str] | None = None) -> int:
    analisador = construir_analisador()
    argumentos = analisador.parse_args(argumentos_linha_comando)

    try:
        configuracao = ConfiguracaoCache(
            arquivo_entrada=argumentos.arquivo_entrada,
            politica_escrita=argumentos.politica_escrita,
            tamanho_bloco=argumentos.tamanho_bloco,
            numero_linhas=argumentos.numero_linhas,
            associatividade=argumentos.associatividade,
            tempo_hit=argumentos.tempo_hit,
            politica_substituicao=argumentos.politica_substituicao,
            tempo_leitura_mp=argumentos.tempo_leitura_mp,
            tempo_escrita_mp=argumentos.tempo_escrita_mp,
            semente_aleatoria=argumentos.semente_aleatoria,
        )
        simulador = SimuladorCache(configuracao)
        simulador.executar()
        simulador.imprimir_resultados()
    except (OSError, ValueError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(principal())
