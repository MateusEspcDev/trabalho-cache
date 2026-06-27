# Simulador de Memória Cache

Simulador de memória cache associativa por conjunto desenvolvido em Python.

O programa lê um arquivo com endereços de memória e operações de leitura/escrita, simulando o comportamento da cache conforme os parâmetros informados.

## Requisitos

* Python 3.10 ou superior
* Não é necessário instalar bibliotecas externas

## Arquivos

```text
simulador_cache.py
teste.cache.txt
oficial.cache.txt
README.md
```

## Formato do arquivo de entrada

Cada linha deve ter um endereço hexadecimal e uma operação:

```text
0020a858 R
05fea840 W
001947a0 R
```

Onde:

* `R` = leitura
* `W` = escrita

## Como executar

Exemplo:

```bash
python simulador_cache.py teste.cache.txt 0 128 64 4 4 LRU 60 60
```

Parâmetros:

```text
arquivo
política de escrita: 0 write-through ou 1 write-back
tamanho do bloco
número de linhas da cache
associatividade
tempo de hit
política de substituição: LRU ou ALEATORIA
tempo de leitura da memória principal
tempo de escrita da memória principal
```

## Exemplo

```bash
python simulador_cache.py oficial.cache.txt 1 128 64 4 4 LRU 60 60
```

## Funcionalidades

O simulador implementa:

* write-through
* write-back
* LRU
* política aleatória
* dirty bit
* write-allocate
* write-non-allocate
* cálculo de taxa de acerto
* contagem de leituras e escritas na memória principal
* cálculo do tempo médio de acesso

## Saída

Ao final, o programa mostra:

* parâmetros usados
* total de leituras e escritas
* leituras e escritas na memória principal
* taxa de acerto de leitura
* taxa de acerto de escrita
* taxa de acerto global
* tempo médio de acesso
