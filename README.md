# 🦠 ZooScan
### 🔬 Machine Learning aplicado à investigação de manifestações cutâneas associadas a doenças infecciosas e zoonóticas.

![Status](https://img.shields.io/badge/Status-Em%20desenvolvimento-yellow)
![Python](https://img.shields.io/badge/Python-3.x-blue)
![Machine Learning](https://img.shields.io/badge/Machine%20Learning-Experimental-green)

## 📌 Sobre o projeto

O **ZooScan** é um projeto experimental que explora a aplicação de Ciência de Dados, Machine Learning e Visão Computacional na análise de imagens de manifestações cutâneas associadas a doenças infecciosas, incluindo condições de interesse zoonótico.

A proposta é desenvolver um modelo capaz de identificar padrões visuais e realizar uma classificação experimental entre diferentes categorias dermatológicas.

O projeto investiga o potencial das imagens digitais como recurso complementar à triagem e à investigação em saúde pública, considerando as limitações da análise exclusivamente visual.

O **ZooScan** integra conhecimentos de Medicina Veterinária, Ciência de Dados e tecnologia, com foco no desenvolvimento responsável de soluções experimentais baseadas em inteligência artificial.

## 💡 Motivação

Doenças infecciosas que apresentam manifestações cutâneas podem representar desafios para a saúde pública, especialmente em contextos que exigem investigação, monitoramento e identificação de possíveis casos.

Nesse cenário, técnicas de inteligência artificial e análise de imagens podem contribuir para explorar padrões visuais e desenvolver ferramentas experimentais de apoio à investigação.

O ZooScan busca estudar essas possibilidades por meio de um pipeline de preparação de dados, treinamento, avaliação e disponibilização experimental de um modelo de classificação de imagens.

## 🎯 Objetivo geral

Desenvolver um protótipo experimental baseado em Machine Learning e Visão Computacional para classificação de imagens de manifestações cutâneas associadas a diferentes condições dermatológicas, incluindo doenças infecciosas de interesse zoonótico.

## 📋 Objetivos específicos

- Pesquisar e avaliar bases públicas de imagens dermatológicas.
- Realizar análise exploratória e auditoria de integridade dos dados.
- Investigar duplicidades, distribuição das classes e possíveis vazamentos entre conjuntos.
- Desenvolver um pipeline de preparação e processamento de imagens.
- Investigar arquiteturas de Deep Learning e Transfer Learning.
- Treinar modelos experimentais de classificação.
- Avaliar o desempenho utilizando métricas adequadas para classificação multiclasse.

#

## 🛠️ Tecnologias e ferramentas

| Tecnologia             | Aplicação                                                          |
| ---------------------- | ------------------------------------------------------------------ |
| Python                 | Desenvolvimento do pipeline                                        |
| Pandas                 | Manipulação e análise de dados                                     |
| NumPy                  | Operações numéricas                                                |
| Pillow (PIL)           | Leitura e processamento de imagens                                 |
| PyTorch                | Desenvolvimento e treinamento do modelo (em validação no ambiente) |
| Scikit-learn           | Métricas e avaliação experimental                                  |
| Matplotlib             | Visualização de dados e resultados                                 |
| PowerShell             | Auditoria e automação de arquivos                                  |
| HTML, CSS e JavaScript | Interface web                                                      |
| PHP                    | Backend da aplicação                                               |
| MySQL                  | Persistência de dados                                              |
| Git e GitHub           | Versionamento e documentação                                       |

## 📂 Dataset e organização dos dados

O conjunto atualmente em auditoria apresenta seis classes principais:

- Chickenpox
- Cowpox
- Healthy
- HFMD
- Measles
- Monkeypox

A classificação dessas categorias corresponde à organização dos diretórios do conjunto de imagens. A adequação dos rótulos e sua interpretação científica ainda precisam ser verificadas.

Também foram identificadas coleções adicionais:

- `Monkeypox_augmented`
- `Others_augmented`

A finalidade dessas coleções e sua utilização no treinamento ou na avaliação ainda serão definidas.

### Inventário preliminar

| Indicador                                              | Resultado |
| ------------------------------------------------------ | --------: |
| Arquivos de imagem analisados                          |    44.011 |
| Arquivos originais contabilizados nas pastas dos folds |     3.775 |
| Arquivos aumentados contabilizados                     |    40.236 |
| Formato identificado                                   |      JPEG |
| Arquivos com erro na auditoria técnica                 |         0 |
| Grupos com hashes SHA-256 repetidos                    |     4.968 |
| Arquivos envolvidos em grupos com hash repetido        |    13.586 |

**Observação:** os números representam arquivos encontrados nas estruturas analisadas, não necessariamente imagens únicas. As partições dos diferentes folds podem conter imagens repetidas intencionalmente.

### Auditoria de integridade

Foram realizadas verificações de:

- Integridade técnica e leitura dos arquivos.
- Formatos e dimensões das imagens.
- Duplicidades binárias por SHA-256.
- Relações entre coleções aumentadas e classes principais.
- Possíveis duplicidades entre conjuntos de treinamento, validação e teste.

A auditoria técnica identificou 44.011 arquivos JPEG válidos, sem erros de leitura.

Foram encontrados 174 grupos de hashes compartilhados entre `Others_augmented` e as estruturas principais. Esses casos estão em investigação para compreender a origem e a classificação das imagens.

Também foram identificados três grupos suspeitos de duplicidade dentro de folds, ainda pendentes de inspeção.

Nenhuma imagem foi removida como resultado dessas auditorias.

## 🚀 Etapas de desenvolvimento

### 1. Definição do problema

- [x] Definição do tema.
- [x] Definição do nome do projeto.
- [x] Delimitação inicial do objetivo.

### 2. Pesquisa e inventário dos dados

- [x] Identificação das classes principais.
- [x] Inventário preliminar dos arquivos.
- [x] Contagem por classes e partições.
- [x] Identificação das coleções aumentadas.

### 3. Auditoria e integridade dos dados

- [x] Verificação de formatos e dimensões.
- [x] Verificação de integridade técnica.
- [x] Auditoria de duplicidades por SHA-256.
- [x] Identificação de cruzamentos com `Others_augmented`.
- [ ] Investigação dos grupos compartilhados.
- [ ] Inspeção dos três grupos suspeitos dentro dos folds.
- [ ] Verificação completa de possíveis vazamentos.
- [ ] Definição da estratégia definitiva de utilização dos dados.

### 4. Preparação dos dados

- [ ] Definição da estratégia de pré-processamento.
- [ ] Padronização das dimensões de entrada.
- [ ] Normalização das imagens.
- [ ] Definição das transformações de aumento de dados.
- [ ] Estruturação dos carregadores de dados.

### 5. Desenvolvimento do modelo

- [ ] Validação do ambiente de treinamento.
- [ ] Seleção da arquitetura.
- [ ] Implementação do modelo baseline.
- [ ] Treinamento experimental.
- [ ] Ajustes e experimentos.
- [ ] Avaliação dos resultados.

### 6. Desenvolvimento da aplicação

- [ ] Finalização da interface.
- [ ] Desenvolvimento do serviço de inferência.
- [ ] Integração entre backend e modelo.
- [ ] Testes de comunicação e processamento.
- [ ] Tratamento de erros e indisponibilidade.

### 7. Documentação e entrega

- [ ] Documentação da metodologia.
- [ ] Registro dos experimentos.
- [ ] Registro das limitações.
- [ ] Testes finais.
- [ ] Preparação da apresentação.

## 📊 Avaliação experimental do modelo

O desempenho será avaliado por métricas de classificação multiclasse:

| Métrica                | Finalidade                                                              |
| ---------------------- | ----------------------------------------------------------------------- |
| Acurácia               | Proporção geral de classificações corretas                              |
| Precisão               | Proporção de previsões positivas corretas por classe                    |
| Recall (sensibilidade) | Capacidade de identificar corretamente os exemplos de cada classe       |
| Especificidade         | Capacidade de reconhecer corretamente exemplos negativos de cada classe |
| F1-score               | Equilíbrio entre precisão e recall                                      |
| Matriz de confusão     | Identificação dos padrões de erro entre classes                         |

Também serão consideradas:

- Métricas individuais por classe.
- Média macro e ponderada.
- Falsos positivos e falsos negativos.
- Desempenho em dados não utilizados durante o treinamento.
- Possíveis efeitos de desbalanceamento e duplicidade.

Os resultados somente serão apresentados após a execução dos experimentos e a validação dos procedimentos de avaliação.

## 🏗️ Arquitetura prevista

A aplicação está sendo planejada com componentes separados:

- **Frontend:** HTML, CSS e JavaScript.
- **Backend:** PHP.
- **Banco de dados:** MySQL.
- **Serviço de inteligência artificial:** Python, responsável pelo processamento e pela inferência do modelo.

A comunicação entre o backend e o serviço Python será realizada por meio de uma API, permitindo separar as responsabilidades da aplicação e do processamento de Machine Learning.

A arquitetura ainda está em desenvolvimento e será ajustada conforme a infraestrutura de hospedagem e os requisitos de execução.

## ⚠️ Limitações e responsabilidade

O ZooScan é um protótipo experimental e não possui validação clínica para diagnóstico médico ou veterinário.

A classificação gerada pelo modelo não substitui avaliação profissional, exames laboratoriais, investigação clínica ou procedimentos epidemiológicos.

Imagens dermatológicas podem apresentar semelhanças visuais entre condições distintas. Além disso, diferenças de iluminação, resolução, representatividade dos dados e qualidade dos rótulos podem influenciar os resultados.

O projeto não deve ser utilizado como ferramenta autônoma de diagnóstico ou decisão clínica.

São considerados princípios de privacidade, proteção de dados, segurança da informação e uso responsável de imagens.

## 🏷️ Acompanhamento de versões

| Versão | Etapa                                     |
| ------ | ----------------------------------------- |
| v0.1.0 | Estrutura inicial e definição do problema |
| v0.2.0 | Inventário e auditoria dos dados          |
| v0.3.0 | Preparação e processamento das imagens    |
| v0.4.0 | Desenvolvimento experimental do modelo    |
| v0.5.0 | Avaliação experimental                    |
| v0.6.0 | Desenvolvimento e integração da aplicação |
| v1.0.0 | Primeira versão documentada               |

## 👩‍💻 Autoria

Projeto desenvolvido por **Taynara Santos**, como iniciativa de estudo e aplicação prática de Ciência de Dados, Machine Learning e Visão Computacional, conectando conhecimentos de Medicina Veterinária e tecnologia.
