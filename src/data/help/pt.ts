import type { HelpSection } from "../help";

/** Help & FAQ in Brazilian Portuguese; same sections, numbers and examples as the English (src/data/help.ts). */
export const helpPt: HelpSection[] = [
  {
    id: "data",
    title: "Preços e atualização",
    items: [
      {
        q: "De onde vêm os preços?",
        a: ["Dos dados da casa de leilões do World of Warcraft Forever publicados pela Blizzard para as Américas (US), a Europa, a Coreia e Taiwan. As Américas e a Europa têm 12 casas cada (PvP, Normal, RP e RP-PvP; Aliança, Horda e Blackwater neutra); a Coreia e Taiwan têm as de PvP e Normal. Os índices de preços cobrem as Américas por enquanto."],
      },
      {
        q: "Estão atualizados?",
        a: [
          "Os dados da Blizzard mudam mais ou menos uma vez por hora e o GoldCandle os coleta toda vez. As telas mostram há quanto tempo os preços foram atualizados; a lista de favoritos também mostra quando a próxima atualização é esperada. Puxe para baixo para atualizar.",
          "Sem conexão, você vê os últimos preços salvos no seu celular.",
        ],
      },
      {
        q: "O que são preço de mercado e menor arremate?",
        a: [
          "O menor arremate é a unidade mais barata à venda agora. O preço de mercado é o preço típico da parte mais barata dos anúncios, assim um leilão absurdo não o mexe.",
          "Os preços são em ouro, prata e cobre, como no jogo: 1g = 100s = 10.000c. Exemplo: 12g 50s 00c são doze ouros e meio.",
        ],
      },
      {
        q: "As vendas são reais?",
        a: ["A casa de leilões mostra anúncios, não vendas. \"Volume\" é a quantidade anunciada. As vendas por dia são uma estimativa a partir de leilões que somem antes de poder expirar (comprados ou cancelados)."],
      },
      {
        q: "Até quando vai o histórico?",
        a: ["Os preços diários vão até a semana de lançamento (4 de novembro de 2026) e os preços por hora começam em 18 de novembro. As casas neutras Blackwater começam depois."],
      },
    ],
  },
  {
    id: "indexes",
    title: "Índices e rebalanceamento",
    items: [
      {
        q: "O que é o GoldCandle 100?",
        a: ["Um índice de preços dos 100 itens que mais movimentam ouro numa casa de leilões, como um índice de ações. Outros índices acompanham ervas, minérios e barras, tecido, couro, materiais de encantamento, elementais, consumíveis e preparação de raide. 100 é o nível no início; 50 significa que a cesta custa mais ou menos a metade."],
      },
      {
        q: "Como é calculado?",
        a: ["Cada item tem um peso pelo ouro que movimenta por dia, com um limite para que nenhum item domine o índice. O índice acompanha a média geométrica ponderada das variações de preço, então um preço que dobra e outro que cai pela metade se anulam. Os preços são suavizados ao longo de várias horas e os picos são limitados."],
      },
      {
        q: "Quando a cesta muda?",
        a: [
          "As revisões acontecem no reset semanal, terça 15:00 UTC: toda semana durante o lançamento (10, 17 e 24 de novembro), depois no primeiro reset de cada mês. Em janeiro, abril, julho e outubro a cesta é refeita com os últimos 14 dias.",
          "Uma revisão nunca mexe no nível: só os preços mexem. A tela Índices lista o que cada revisão adicionou e removeu.",
        ],
      },
      {
        q: "Por que falta um índice na minha casa?",
        a: ["Um índice precisa de pelo menos 5 itens negociados ativamente nessa casa."],
      },
    ],
  },
  {
    id: "flips",
    title: "Revendas e criação",
    items: [
      {
        q: "O que conta como revenda na aba Mercado?",
        a: [
          "Um item que vende pelo menos 3 por dia cujo menor arremate está pelo menos 15% abaixo da média de 7 dias, e cuja revenda ainda rende pelo menos 10% e 10s após a taxa da casa de leilões. O preço de revenda é o preço de mercado, nunca acima da média de 7 dias.",
          "Exemplo: compre por 12g 50s e revenda por 15g. A taxa de 5% leva 75s, então você recebe 14g 25s: um lucro de 1g 75s.",
        ],
      },
      {
        q: "Quanto é a taxa da casa de leilões?",
        a: ["5% nas casas da Aliança e da Horda, 15% na casa neutra Blackwater. Nenhum lucro inclui os depósitos."],
      },
      {
        q: "Como o lucro da criação é calculado?",
        a: [
          "O preço do item após a taxa menos o custo dos materiais: a receita mais barata, com todos os reagentes precificados (reagentes de comerciante pelo preço do comerciante).",
          "Exemplo: materiais 3g 20s, item vendido por 4g. Após a taxa de 5% você recebe 3g 80s: um lucro de 60s.",
        ],
      },
      {
        q: "O lucro é garantido?",
        a: ["Não. Os números mostram o mercado como ele está agora. Os preços mudam, e outros jogadores podem cobrir seu preço antes de o seu leilão vender."],
      },
    ],
  },
  {
    id: "alerts",
    title: "Alertas",
    items: [
      {
        q: "Como crio um alerta de preço?",
        a: ["Abra o gráfico de um item, toque no sino, escolha \"cai para\" ou \"sobe para\" e digite um preço em ouro (12,5 significa 12g 50s). O alerta dispara uma vez; ative-o de novo na aba Alertas."],
      },
      {
        q: "O que são alertas de ofertas?",
        a: ["Na aba Alertas, vigie uma lista de favoritos inteira: você é avisado quando o menor arremate de um item está 20%, 30% ou 50% abaixo da média de 7 dias, se ele vende todo dia e você economizaria pelo menos 10s. O mesmo item só é avisado de novo depois que o preço se recupera, e nunca duas vezes em 12 horas."],
      },
      {
        q: "Quando os alertas são verificados?",
        a: ["Enquanto o app está aberto e, no Android, a cada 30 minutos mais ou menos em segundo plano. O celular decide a hora exata e a economia de bateria pode atrasar. Permita notificações do GoldCandle nas configurações do Android."],
      },
    ],
  },
  {
    id: "app",
    title: "O app e seus dados",
    items: [
      {
        q: "Preciso de uma conta?",
        a: ["Não, não há conta. Suas listas, alertas e ajustes ficam no seu celular, e desinstalar o app os apaga."],
      },
      {
        q: "Tem anúncios?",
        a: ["O app para Android mostra um pequeno banner do Google AdMob acima da barra de abas nas telas principais, nunca em Ajustes, Ajuda ou na política de privacidade. Onde a lei exige, a pergunta de consentimento do Google vem primeiro; a política de privacidade explica o que o Google recebe. Quando o Google Play oferece, Ajustes tem Remover anúncios: um pagamento e o banner some. Ajustes também pode oferecer um vídeo curto, só se você quiser assistir, que esconde o banner por 24 horas."],
      },
      {
        q: "É um app oficial da Blizzard?",
        a: ["Não. O GoldCandle é um projeto independente de fãs, sem ligação com a Blizzard Entertainment nem endossado por ela."],
      },
    ],
  },
];
