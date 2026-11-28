# Energia, luz e eletricidade sem a rede

## Prioridades de energia

1. **Luz** (lanternas, lamparinas).
2. **Comunicação** (rádio, carregar celular para usar mapas e arquivos offline).
3. **Conservação de alimentos e remédios** (geladeira para insulina, por exemplo).
4. **Bombeamento de água**, ferramentas.

Economize: luz de LED gasta até 10 vezes menos que lâmpada incandescente.

## Luz sem eletricidade

- **Lanternas de LED a pilha, dínamo (manivela) ou solar.** Prefira modelos que usam pilhas comuns (AA/AAA) e tenha pilhas recarregáveis NiMH.
- **Lamparinas/velas:** prefira lanternas a pilha. Use só lamparinas próprias com o combustível indicado e suportes estáveis, longe de roupas de cama e crianças; apague antes de dormir ou sair. Não improvise lamparinas de pote de vidro ou gordura.
- **Garrafa de luz (litro de luz):** garrafa PET com água e um pouco de água sanitária encaixada no telhado ilumina cômodos durante o dia como uma lâmpada de ~50 W.

## Sistema solar simples (o mais útil a longo prazo)

Componentes:
1. **Painel solar** (ex.: 100–200 W, 12 V ou 18 V nominal).
2. **Controlador de carga** (PWM ou MPPT) — obrigatório, protege a bateria.
3. **Bateria** (12 V): de lítio LiFePO4 (dura mais, 2.000+ ciclos) ou chumbo-ácido estacionária/automotiva (mais barata, não descarregue abaixo de 50%).
4. **Inversor** (12 V → 127/220 V) somente se precisar de aparelhos de tomada; use carregador USB regulado compatível ou iluminação de 12 V compatível com a tensão, com fusíveis adequados; nunca ligue USB diretamente à bateria de 12 V.

**Conta rápida:** energia (Wh) = potência (W) × horas.
- Um painel de 100 W gera, em média, **300–500 Wh por dia** no Brasil (3–5 horas de sol pleno equivalente).
- Celular: ~15 Wh por carga. Lâmpada LED 9 W por 5 h: 45 Wh. Rádio: 5 Wh. Notebook: 50–80 Wh por carga.
- Geladeira pequena eficiente: ~600–1.000 Wh/dia (precisa de 2–3 painéis e bateria grande).

Ligações: painel → controlador → bateria → cargas. Use fusível perto da bateria. Bitola de fio adequada (12 V exige fios grossos para não esquentar).

## Baterias de carro e geradores

- Uma bateria de carro pode alimentar equipamentos compatíveis de 12 V com conectores adequados e fusíveis. Nunca ligue um motor dentro da garagem para carregá-la; o escapamento é perigoso. Proteja os terminais contra curto-circuito.
- **Gerador a combustão:** sempre **ao ar livre**, a mais de 6,1 m (20 pés) de portas, janelas e entradas de ventilação, com escape longe dos edifícios. Use alarmes de CO com bateria. Monóxido de carbono mata. Guarde combustível em galões próprios; gasolina estraga em 3–6 meses sem estabilizador (diesel dura mais).
- Nunca alimente a instalação da casa ligando um gerador à tomada da parede. Para circuitos da casa, um eletricista qualificado deve instalar uma conexão de transferência aprovada. Caso contrário, conecte aparelhos adequados diretamente com cabos externos de capacidade correta, seguindo as instruções do gerador.

## Energia mecânica e outras

- **Bicicleta com dínamo/gerador** carrega baterias pequenas (esforço considerável para pouca energia).
- **Microgerador hidráulico** em córrego com desnível: gera energia 24 h — excelente se existir a fonte.
- **Lenha:** a energia mais simples para cozinhar e aquecer. Maneje: corte galhos em vez de árvores inteiras, plante árvores de crescimento rápido, seque a lenha por meses (lenha verde rende metade e faz muita fumaça).
- **Fogão solar** para cozinhar sem lenha (veja [Comida](04-food.md)).

## Dispositivos e dados

Mantenha informações offline disponíveis quando faltar energia ou internet: guarde cópias dos dados em dispositivos carregados.

- Mantenha este kit (Emergency AI + bases Kiwix) em **pendrive e HD externo**, e uma cópia num notebook de baixo consumo.
- Um notebook rodando a IA local gasta ~30–60 W enquanto responde; um computador pequeno (mini PC, Raspberry Pi 5) gasta ~5–15 W.
- Proteja eletrônicos de umidade (sílica, sacos herméticos) e de picos de energia.

> Fontes: CDC — Generator safety and carbon monoxide (https://www.cdc.gov/carbon-monoxide/); CRESESB/CEPEL — Manual de Engenharia para Sistemas Fotovoltaicos (2014); Liter of Light (litrodeluz).

> Correções de segurança verificadas 2026-11-28: [Red Cross: generator safety](https://www.redcross.org/get-help/how-to-prepare-for-emergencies/types-of-emergencies/power-outage/safe-generator-use.html), [CDC: CO prevention](https://www.cdc.gov/carbon-monoxide/about/index.html).

> 2026-11-28: [USFA: candle fire safety](https://www.usfa.fema.gov/prevention/home-fires/prevent-fires/candle/).
