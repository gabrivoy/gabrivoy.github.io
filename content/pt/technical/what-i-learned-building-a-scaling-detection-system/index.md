---
title: O que aprendi construindo um sistema de detecção de incrustação
date: 2026-12-29
description: Como usamos medições de pressão e vazão para detectar o avanço da incrustação em trocadores de calor e investigar em que condições ela se agravava.
tags: [Machine Learning, Time Series, Industrial AI, Oil and Gas, Feature Engineering, SHAP]
draft: false
---

Enquanto arrumava o escritório para o ano novo, encontrei uns papéis antigos. Fui dar uma olhada e, no meio deles, achei umas anotações e uns esboços de um projeto que desenvolvi há alguns anos e pelo qual tenho um carinho especial até hoje. Foi um dos projetos mais legais em que trabalhei naquela empresa. Resolvi então compartilhar um pouco do que aprendi construindo um sistema de detecção de incrustação em trocadores de calor na indústria de óleo e gás.

Em um trocador de calor, dois fluidos trocam calor através de uma parede. Na indústria de óleo e gás, é comum que esses fluidos contenham sedimentos, hidrocarbonetos pesados e minerais que podem se acumular nessa superfície. O nome geral desse acúmulo é *fouling*. Quando os minerais dissolvidos precipitam e formam um depósito, temos o que chamamos de incrustação mineral (*scaling*).

Os depósitos dificultam a passagem de calor pela parede. Sabe quando você cobre parte da saída da mangueira com o dedo? A pressão aumenta e a água sai com tudo. Dentro do tubo, os depósitos fazem o papel do dedo na ponta da mangueira e deixam menos espaço para o fluido passar. Para manter a mesma vazão numa passagem mais estreita, em geral é preciso uma diferença de pressão maior entre a entrada e a saída. Essa diferença é a queda de pressão (ΔP) que a gente media.

{{< figure src="figures/tubes.svg" alt="Cortes de dois tubos com o mesmo diâmetro externo. No segundo, os depósitos estreitam a passagem do fluido." caption="Os depósitos afetam tanto a troca de calor quanto o escoamento. Usamos a mudança na resistência ao escoamento para buscar sinais de incrustação." >}}

Quando chega a hora de fazer uma limpeza química, a equipe pode ter que tirar o trocador de operação. Isso costuma exigir uma parada, e uma parada na indústria custa caro. Quando liderei esse projeto, a gente queria avisar os operadores mais cedo de que a incrustação estava piorando e indicar quais condições do processo valia a pena investigar naquele momento.

Começamos com um limite simples. Se a queda de pressão medida ultrapassasse o valor de projeto por uma certa margem, disparávamos um alarme. O problema é que a queda de pressão podia ficar acima desse limite por semanas. A incrustação raramente diminui por conta própria. Mesmo que o operador conseguisse estabilizar o processo, os depósitos continuavam lá. Na manhã seguinte, ele encontrava o mesmo alarme. Tínhamos duas opções.

- Com um limite baixo, o alarme ficava ligado o tempo todo. Era difícil de gerenciar e não trazia nenhuma informação nova sobre o estado do equipamento.
- Com um limite alto, quando o alarme disparava, já era tarde para agir.

Acabamos dividindo o problema em duas etapas. Primeiro, usamos a curva de projeto do trocador e duas médias móveis para identificar os períodos de piora. Depois, treinamos um classificador para investigar quais condições de operação e tratamentos químicos estavam associados a esses períodos.

O projeto mudou de rumo quando tive a ideia de trocar a pergunta *Tem incrustação nesse trocador?* por *A incrustação está piorando?* Com essa mudança, ficou mais fácil dar ao operador uma informação útil a cada alarme.

Usei dados sintéticos para recriar um dos gráficos que eu usava no projeto. Repare nos pontos perto de 100% da vazão de projeto. Em alguns períodos, a queda de pressão ficava perto do esperado. Em outros, passava do dobro do valor esperado. Como saber quando ela começava a piorar?

{{< figure src="figures/operation.svg" alt="Pontos azuis se agrupam bem acima da curva de projeto. Na mesma faixa de vazão, os pontos verdes e amarelos mais recentes ficam perto da curva." caption="Cada ponto representa uma leitura simulada. A cor indica a ordem dos períodos, do roxo ao amarelo. Os dois eixos mostram percentuais dos respectivos valores de projeto. As linhas tracejadas marcam a margem de ±10% em torno da curva." >}}

Omiti os identificadores dos equipamentos, as tags da planta e as datas. Refiz o exemplo que vamos explorar aqui com dados sintéticos. É dessa simulação que vêm as métricas de desempenho e a ordem de importância das variáveis que mostro a seguir.

## 1. Está alto ou está piorando?

Mesmo num trocador limpo, a queda de pressão costuma aumentar com a vazão. E essa relação não é linear. Sempre que eu via uma leitura de pressão, a primeira coisa que queria saber era quanto fluido passava pelo trocador naquele momento.

A curva do equipamento nos dava uma queda de pressão de referência para cada vazão. Deixamos uma margem dos dois lados da curva para acomodar as variações normais da operação, o ruído dos sensores e as imprecisões da própria curva. Chamamos esse intervalo de *faixa de admissibilidade*.

{{< figure src="figures/curve.svg" alt="Na vazão de projeto, a queda de pressão esperada é de 40 unidades. O limite superior é 44 e a leitura é 50." caption="Os pontos menores representam os nove primeiros dias. A faixa sombreada corresponde a ±10% da curva de projeto. No dia 10, o trecho de 40 a 44 está dentro da tolerância. As 6 unidades de 44 a 50 excedem o limite." >}}

Quando passamos a acompanhar a distância entre a medição e a curva ao longo do tempo, conseguimos distinguir três situações.

- **Subindo dentro da faixa.** Podia ser o início de um depósito, uma oscilação do processo ou ruído do sensor. Deixávamos passar.
- **Subindo acima da faixa.** Se o excesso continuasse crescendo, queríamos avisar o operador.
- **Estável acima da faixa.** O trocador ainda podia precisar de limpeza. Outro alarme diria muito pouco sobre o que tinha mudado desde ontem.

A queda de pressão absoluta continuava importante para planejar a manutenção. Para esse alarme, eu queria identificar uma subida persistente do excesso.

## 2. Como medir a piora ao longo do tempo

Vamos acompanhar a leitura do dia 10 até chegar ao sinal de tendência. Medimos uma queda de pressão de 50. Quanto disso já era esperado só pela vazão?

Vou chamar o dia de \(t\) e a vazão medida naquele dia de \(Q(t)\). A curva de projeto nos dá um ponto de referência. Na vazão de projeto \(Q_d\), a queda esperada é \(\Delta P_d\). Para calcular a queda esperada em outras vazões, usei uma lei de potência no exemplo sintético.

$$
\Delta P_{\mathrm{th}}(t) = \Delta P_d \left(\frac{Q(t)}{Q_d}\right)^n
$$

Para a simulação, escolhi \(\Delta P_d = 40\) e \(n = 1{,}8\). A 90% da vazão de projeto, a queda esperada é de aproximadamente 33. No dia 10 estamos na vazão de projeto, então a razão vale 1 e a curva nos dá 40.

Repetindo a conta a cada dia, obtemos uma segunda curva de pressão. Nos primeiros dias, as duas sobem e descem juntas conforme a vazão varia. Depois, a queda medida começa a se afastar da teórica.

{{< figure src="figures/delta.svg" alt="As quedas de pressão medida e teórica variam juntas no início. No dia 10, a medida chega a 50 e a teórica a 40." caption="O mesmo ponto de operação da curva anterior aparece aqui no dia 10. A distância vertical é a diferença total, antes de descontarmos a tolerância." >}}

A distância vertical entre as curvas é o **resíduo** \(r\). Ele indica quanto a queda medida \(\Delta P_m\) ficou acima ou abaixo da queda teórica \(\Delta P_{\mathrm{th}}\) para a vazão daquele dia.

$$
r(t) = \Delta P_m(t) - \Delta P_{\mathrm{th}}(t)
$$

$$
r(10) = 50 - 40 = 10
$$

### Por que multiplicar por K?

Imagine que eu encontre a mesma diferença de 10 num dia em que a vazão foi bem menor. Será que as duas leituras deveriam ter o mesmo peso na média móvel?

Usamos um **fator de correção de vazão** \(K\) para colocar as diferenças na mesma escala de referência. Dividimos a vazão de projeto pela vazão medida e elevamos o resultado ao quadrado. A conta só vale para vazões positivas.

$$
K(t) = \left(\frac{Q_d}{Q(t)}\right)^2
$$

$$
r_N(t) = K(t)\,r(t)
$$

No dia 10, \(K = 1\), então o resíduo normalizado \(r_N\) continua valendo 10. Com metade da vazão de projeto, \(K = 2^2 = 4\) e a mesma diferença passaria a valer 40. Dá no mesmo multiplicar as duas quedas de pressão por \(K\) antes de subtrair uma da outra.

Os expoentes têm funções diferentes. O 1,8 descreve a curva de projeto sintética. O quadrado em \(K\) faz parte da aproximação que usamos para comparar leituras em vazões diferentes.

### Quanto chega ao detector?

Neste exemplo, a tolerância é de 10%. No dia 10, são 4 unidades além das 40 esperadas. Das 50 que medimos, só 6 passam do limite superior de 44.

Chamei de \(E\) o **excesso acima do limite**, já corrigido pela vazão. Desconto a margem do resíduo e multiplico o que sobrou por \(K\). O \(\max\) na fórmula só serve para trocar por zero qualquer resultado negativo dentro dos parênteses.

$$
E(t) = K(t)\max\left(0, r(t) - 0{,}10\,\Delta P_{\mathrm{th}}(t)\right)
$$

No dia 10, \(K = 1\). A conta fica assim.

$$
E(10) = 1 \times (10 - 0{,}10 \times 40) = 6
$$

Uma leitura de 43 na mesma vazão daria um resíduo de 3 e uma entrada de zero. Por isso o detector não enxerga uma subida gradual que permanece dentro da faixa.

Agora dá para repetir a conta para os dez pontos da curva de projeto, desta vez em ordem cronológica. Nos seis primeiros dias, os resíduos são positivos, mas nenhum supera a margem. No dia 7, o resíduo de 4 passa um pouco do limite. Depois da normalização, sobram só 0,15 unidade.

{{< figure src="figures/bridge.svg" alt="Os resíduos diários viram seis zeros seguidos de 0,15, 2,48, 4,15 e 6. As janelas abrangem os últimos três e sete dias." caption="Cada coluna representa um dia. As duas médias usam a linha de baixo, inclusive os zeros. Arredondei os valores para exibição." >}}

## 3. Como detectar uma tendência de piora

Queríamos uma regra que um engenheiro pudesse conferir no histórico de pressão. Olhe a última linha da figura anterior. Como a média dos últimos três dias se compara à dos últimos sete?

Chamei a diferença entre as duas de **sinal de tendência** \(S\). Quando \(E\) sobe, a média curta dispara na frente. Se \(E\) ficar em 6 por uma semana, as duas médias chegam a 6 e \(S\) volta a zero. Era justamente nessa situação que o nosso primeiro alarme passava semanas ligado.

$$
S(t) = \mathrm{MM}_3(E)_t - \mathrm{MM}_7(E)_t
$$

No dia 10, a média móvel de três dias usa 2,48, 4,15 e 6. Dá cerca de 4,21. A média de sete dias ainda inclui três zeros e fica em torno de 1,83.

$$
S(10) \approx 4{,}21 - 1{,}83 = 2{,}38
$$

Escolhi um limiar de 1,5 para a simulação. No dia 9, \(S\) era 1,29. Hoje passou do limiar. Temos um único dia marcado e ainda é cedo para saber se a subida vai durar. Na operação, ajustamos os limiares manualmente com base no histórico e nas condições de cada trocador.

Para mostrar como tratamos os dias seguintes, simulei diretamente uma série de \(E\) mais longa e ruidosa. Apliquei o mesmo limiar, juntei sequências separadas por um único dia abaixo dele e descartei pontos isolados. Este é um trecho dessa outra simulação.

{{< figure src="figures/window.svg" alt="A diferença entre as médias de três e sete dias passa de 1,5 no dia 838 e cai brevemente abaixo do limiar no dia 841." caption="O gráfico superior mostra o excesso e as duas médias móveis. As janelas sombreadas vão de 838 a 842 e de 846 a 848. A queda de um dia em 841 fica dentro da primeira janela." >}}

Há um detalhe de tempo que importa quando vamos treinar o modelo. Olhando para trás, consigo marcar o dia 838 como início da primeira janela. No próprio dia 838, ainda não sei se é um ponto isolado. Preciso da leitura do dia 839 para confirmar.

Testamos três pares de janelas. Nos mesmos 2.000 dias simulados, as médias de **3 e 7 dias** identificaram 159 janelas candidatas. Com **7 e 14 dias**, foram 85. Com **14 e 21 dias**, foram 52. O par mais curto reagiu rápido a mudanças bruscas. Os pares mais longos suavizaram as oscilações diárias, mas demoraram mais para detectar algumas das subidas mais íngremes.

### Quando um evento gera vários alarmes

Chamo de *evento* um período em que suspeitamos que a incrustação esteja se agravando. Um único evento pode gerar várias janelas candidatas à medida que a vazão oscila e o sinal cruza o limiar nos dois sentidos. O *alarme* é o aviso que decidimos enviar ao operador. Não queríamos que cada janela virasse um aviso.

Nosso primeiro filtro guardava o maior excesso de queda de pressão observado durante uma janela de alarme. Só deixávamos passar outro alarme se o novo pico superasse esse máximo menos uma pequena tolerância. Isso reduziu os avisos repetidos durante uma subida.

Quando examinei um período mais longo do histórico, percebi que o filtro também havia suprimido anos de novos alarmes. Um episódio particularmente grave tinha estabelecido um recorde. Mesmo depois da limpeza do trocador, cada nova subida continuava sendo comparada com aquele pico. Eu tinha conseguido criar um filtro capaz de silenciar todos os alarmes novos. 🤦🏻

{{< figure src="figures/history.svg" alt="O sinal simulado atinge o pico no dia 818. O filtro de pico bloqueia os alarmes seguintes, enquanto o filtro com reinício detecta novas subidas." caption="Cada traço marca o início de uma janela mantida no teste retrospectivo. As três linhas usam o mesmo histórico de pressão." >}}

Nesta simulação, o pico do dia 818 chega a 123,6 unidades. Do dia 820 em diante, o detector encontra 88 janelas candidatas. O filtro não deixa passar nenhuma.

Demos ao filtro uma forma de esquecer o pico anterior. Podíamos zerar a memória quando o excesso chegasse a zero, mas na prática a queda de pressão raramente voltava à faixa de tolerância. Na simulação, reiniciar o filtro em 15 unidades recupera 78 daquelas 88 janelas. Se o valor for alto demais, uma queda passageira já traz de volta os alarmes repetidos. Revisei essas janelas com os operadores antes de fechar os ajustes.

## 4. A relação entre as variáveis do processo e os eventos de piora

Manter o detector separado do classificador XGBoost funcionou bem na prática. O detector avisava quando valia a pena olhar para o equipamento. O classificador ajudava os operadores a escolher quais condições do processo investigar primeiro.

Essa divisão também ajudou a avaliar o produto. Estávamos chamando o operador na hora certa? Quando ele recebia o aviso, a gente ajudava a decidir por onde começar a investigação? Dava para mudar o classificador sem mudar o significado do alarme.

### De mais de 50 sensores a oito entradas

Partimos de leituras de mais de 50 sensores. Limpamos os dados, alinhamos os horários, agregamos as leituras em intervalos comuns e fizemos uma série de cálculos com a equipe de processo. No fim, sobravam oito ou nove variáveis para o classificador. A conta da pressão que acabamos de fazer dá uma ideia do trabalho que uma única variável podia dar.

Usei oito entradas na simulação. Os nomes abaixo valem só para este exemplo.

- **Condição do equipamento.** `feature_a` é o excesso de queda de pressão normalizado da véspera, \(E(t-1)\).
- **Condições de processo.** `process_a` a `process_d` descrevem aspectos diferentes do regime de operação. Elas variam um pouco em conjunto, cada uma com seu próprio ruído e tempo de resposta.
- **Tratamento e estabilidade.** `chemical_a` e `chemical_b` representam os níveis de dois tratamentos. `feature_b` acompanha a estabilidade do processo.

Na simulação, comecei pelas condições de operação. Acrescentei à série de pressão da seção 3 uma resposta com atraso. Uma redução temporária de `chemical_a`, por exemplo, tende a aumentar o excesso nos dias seguintes. O segundo tratamento responde a mudanças de estabilidade. Só então rodei o detector para gerar os rótulos.

Para ganhar tempo de reação para a equipe, eu começaria definindo o momento exato em que precisamos da previsão.

### O que dava para saber ontem?

Volte ao dia 10. Usei a leitura de pressão daquele dia para calcular \(S = 2{,}38\). Se eu pedir ao XGBoost que preveja o cruzamento na noite anterior e entregar a pressão do dia 10, já dei parte da resposta. É o que chamamos de *proxy leakage*.

Eu ainda usaria a pressão de ontem. Ela diz algo sobre o estado do trocador e pode haver uma realimentação física. Em certas condições de operação, mudanças de pressão podem afetar a precipitação de mais minerais. Vale olhar o histórico, mesmo sem conseguir dizer só pela pressão o que está acontecendo dentro do tubo.

Dependendo da decisão que a equipe precisa tomar, eu escolheria um de dois alvos.

1. **O alarme vai estar ativo hoje?** Treinaria um classificador XGBoost com os dados disponíveis até o dia \(t-1\). A subida pode começar antes de termos dados suficientes para confirmá-la.
2. **Quanto o resíduo vai mudar na próxima semana?** Usaria regressão para prever \(r_N(t+7)-r_N(t)\). Aqui posso usar a leitura de hoje porque ela é o ponto de partida da previsão.

{{< figure src="figures/forecast.svg" alt="A previsão do alarme usa os 14 dias anteriores até ontem. A previsão da variação do resíduo parte de hoje e vai até o sétimo dia." caption="A última leitura que posso usar depende de quando faço a previsão. Os dois exemplos partem do mesmo histórico de pressão." >}}

Testei a previsão diária de alarme. A figura mostra o histórico que poderíamos consultar. Neste teste, usei só os oito valores da véspera. Dos 2.000 dias simulados, sobram 1.999 com entradas e rótulo.

Marquei um dia como positivo quando \(S\) estava acima de 1,5, a janela já tinha confirmação e o pico até ali tinha passado pelo filtro com reinício em 15. Como no exemplo do dia 838, o primeiro cruzamento recebe zero. Não posso voltar e mudar o rótulo depois de ver a leitura seguinte.

### O que significa o escore de risco

Separei os últimos 400 dias antes de treinar o modelo. Para cada um desses dias, `model.predict_proba(X)[:, 1]` dá o escore de alarme ativo com base nas leituras disponíveis até a véspera. Mantive o limiar de 0,5 que usávamos em produção. O primeiro ponto acima dele marca a detecção do evento. Os dias consecutivos acima do limiar formam um único alarme.

{{< figure src="figures/risk.svg" alt="O escore passa de 0,5 por sete dias seguidos, do dia 1667 ao dia 1673." caption="O alarme previsto mais longo do período de teste. A linha aponta para a primeira detecção e a área sombreada cobre os sete dias de previsão positiva." >}}

No dia 1.667, o escore saltou de 0,097 para 0,609. Durante sete dias, o modelo e o detector concordaram. No dia 1.674, o escore caiu para 0,225 e o detector ainda mantinha o alarme ativo.

Essa é a distinção que eu gostaria de mostrar à operação. O escore estima se o detector vai sinalizar aquele dia. Antes de interpretá-lo como probabilidade, eu verificaria a calibração em dados que o modelo nunca viu. Mesmo assim, ele não nos diz quanta incrustação há dentro do tubo.

### Testando no período de operação seguinte

Uma divisão aleatória com `StratifiedKFold` pode colocar a segunda e a quarta-feira de um mesmo episódio no treino e a terça na validação. Manter proporções parecidas de alarmes em cada partição diz pouco sobre como o modelo vai se sair em um episódio novo, meses depois.

Pra ser justo, muitas vezes o que determina a formação de incrustação é a combinação das condições de operação com as dosagens dos produtos químicos naquele momento. É essa combinação que situa a planta no espaço de variáveis. O tempo, por si só, costuma ter menos peso. Se a ideia é só mapear a região em que a incrustação ocorre, o `StratifiedKFold` é um bom ponto de partida. Ainda assim, comparo os resultados com os do `TimeSeriesSplit` porque as leituras consecutivas de um mesmo episódio são muito correlacionadas. Quando embaralho os dias, testo principalmente se o modelo consegue interpolar dentro de um regime de operação que já conhece. Quando mantenho a ordem cronológica, consigo testar se a fronteira de decisão continua valendo quando o regime muda.

Comparei cinco divisões aleatórias com cinco janelas crescentes de treino usando `TimeSeriesSplit`. Reuni as previsões feitas fora do treino de cada rodada e comparei os mesmos 1.330 dias. O F1 diário, que combina precisão e revocação, foi de 0,468 com os dias embaralhados e 0,420 em ordem cronológica. Eu usaria a segunda estratégia para avaliar previsões para um novo período de operação.

{{< figure src="figures/validation.svg" alt="Divisões aleatórias e cronológicas com F1 diário de 0,468 e 0,420, respectivamente." caption="O intervalo de sete dias no painel central vale só para o exemplo de regressão semanal. As barras comparam os classificadores diários com limiar de 0,5, sem esse intervalo." >}}

Dos 400 dias de teste, o detector marcou 94. O XGBoost acertou 47, deixou passar os outros 47 e marcou mais 18 dias por engano. O F1 de teste foi de 0,591. Aqueles sete dias do gráfico de risco contam como sete acertos nessa métrica. Para o operador, foi um alarme só.

O intervalo no painel do meio merece atenção. Se a validação começa no dia 21, o alvo do dia 14 já usa a leitura do dia 21. Eu encerraria o treino no dia 13 e deixaria de fora os exemplos dos dias 14 a 20. Com uma linha por dia corrido, isso equivale a `gap=7`. Com leituras irregulares, verificaria as datas em que cada resultado fica disponível.

### Como uso o SHAP para decidir o que investigar

No projeto original, a ordem de importância das variáveis no SHAP mudou quando filtramos os alarmes repetidos. Um padrão me chamou a atenção nos dois modelos. Em concentrações mais altas, um dos tratamentos químicos contribuía de forma consistente para reduzir o risco previsto de alarme. Fazia sentido para a equipe, já que usávamos esse tratamento para retardar a formação de depósitos minerais.

Para mostrar como leio esse tipo de resultado sem expor dados da planta, treinei dois modelos com os dados sintéticos. Mantive as datas e as entradas e mudei apenas os rótulos. Um modelo tentava prever todos os cruzamentos confirmados. O outro, só os que passavam pelo filtro de pico.

A metade de cima do gráfico mostra quanto cada variável mexeu nas previsões de cada modelo, em qualquer direção. Para saber se a contribuição aumentou ou reduziu o risco previsto, mantive o sinal dos valores SHAP na metade de baixo.

{{< figure src="figures/shap.svg" alt="A participação de chemical_a sobe de 38,9% para 43,4% após o filtro. A contribuição média vai de +1,25 nos níveis mais baixos a −0,86 nos mais altos." caption="TreeSHAP em 400 dias sintéticos de teste. Acima, a parcela de cada variável na soma das médias absolutas de SHAP. Abaixo, ordenei os dias pelo nível de chemical_a da véspera e os dividi em quatro grupos iguais." >}}

Na simulação, `chemical_a` respondeu por 38,9% do total antes do filtro e 43,4% depois. No modelo com filtro, a contribuição média passou de +1,25 no grupo com os níveis mais baixos para −0,86 no grupo com os mais altos. A unidade aqui é o logaritmo da razão de chances (*log-odds*). Esses valores não são pontos percentuais de risco.

Eu mesmo coloquei essa relação na simulação. Recuperá-la mostra que o modelo captou o padrão. Isso não me diz o que aconteceria se um operador mudasse uma dose.

É aí que eu sentaria com um engenheiro de processo e colocaria os históricos de tratamento e pressão no mesmo eixo de tempo. A dose mudou antes de a pressão começar a subir ou alguém ajustou a dose porque já tinha percebido a subida? O SHAP me ajudava a escolher quais curvas abrir primeiro.

## 5. O que eu faria a seguir

Quando comparamos os resultados com o histórico rotulado manualmente, o sistema se saiu bem tanto na detecção dos episódios de piora quanto na identificação das condições de operação associadas a eles.

A incrustação avança devagar, ao longo de meses. Mesmo com uma janela de sete dias para detectar um episódio, o operador tem tempo de sobra para reagir. Isso ficou ainda mais fácil quando trocamos aquele alarme que vivia ligado por alertas pontuais. Com o modelo da segunda etapa, também conseguíamos explicar o que pesava em cada previsão.

Na prática, o operador nunca recebia sete avisos separados. Agrupávamos os dias consecutivos acima do limiar em um único alarme, que só se encerrava quando o risco caía. Na simulação, usei o F1 diário só como uma forma prática de comparar as estratégias de divisão dos dados nos testes offline.

Entreguei o projeto em cerca de três meses e adoraria ter feito ainda mais. Se retomasse o trabalho, começaria com três experimentos.

1. Compararia as médias móveis com uma média móvel exponencialmente ponderada (EWMA) e um gráfico de somas acumuladas (CUSUM). Mediria quanto tempo cada um leva para detectar uma subida lenta e quantos alarmes repetidos o operador recebe nesse intervalo.
2. Criaria defasagens de um a sete dias, estatísticas em janelas móveis e diferenças absolutas e percentuais usando apenas dados disponíveis no momento da previsão.
3. Compararia o XGBoost com entradas defasadas a um modelo de sequência com uma semana de leituras. Na regressão, verificaria se o modelo supera a previsão de que o resíduo vai permanecer no valor de hoje.

Usaria janelas de treino crescentes e revisaria os resultados episódio por episódio. Se um modelo detectasse dez janelas durante uma subida longa e deixasse passar a subida seguinte inteira, eu gostaria que isso ficasse evidente na avaliação.

### Como reproduzir o exemplo

Salve [reproduce.py](/technical/what-i-learned-building-a-scaling-detection-system/reproduce.py), [model.py](/technical/what-i-learned-building-a-scaling-detection-system/model.py) e [requirements.txt](/technical/what-i-learned-building-a-scaling-detection-system/requirements.txt) na mesma pasta. Usei Python 3.11 em um ambiente virtual. No macOS, o XGBoost também precisa do OpenMP (`brew install libomp`).

```sh
python -m pip install -r requirements.txt
python -B reproduce.py
python -B model.py
```

O primeiro script gera a série de pressão e os gráficos do detector. O segundo treina o XGBoost, imprime as métricas e salva os três gráficos do modelo em `figures/` em inglês e em `figures-pt/` em português. O site usa apenas os SVGs estáticos.
