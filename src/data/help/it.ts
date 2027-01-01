import type { HelpSection } from "../help";

/** Help & FAQ in Italian; same sections, numbers and examples as the English (src/data/help.ts). */
export const helpIt: HelpSection[] = [
  {
    id: "data",
    title: "Prezzi e aggiornamento",
    items: [
      {
        q: "Da dove vengono i prezzi?",
        a: ["Dai dati della casa d'aste di World of Warcraft Forever pubblicati da Blizzard per le Americhe (US), l'Europa, la Corea e Taiwan. Americhe ed Europa hanno 12 case ciascuna (PvP, Normale, GdR e GdR-PvP; Alleanza, Orda e Blackwater neutrale); Corea e Taiwan hanno quelle PvP e Normali. Gli indici dei prezzi coprono le Americhe per ora."],
      },
      {
        q: "Quanto sono aggiornati?",
        a: [
          "I dati di Blizzard cambiano circa una volta all'ora e GoldCandle li raccoglie ogni volta. Le schermate mostrano quanto tempo fa sono stati aggiornati i prezzi; la lista osservati mostra anche quando è atteso il prossimo aggiornamento. Trascina verso il basso per aggiornare.",
          "Senza connessione vedi gli ultimi prezzi salvati sul telefono.",
        ],
      },
      {
        q: "Cosa sono il prezzo di mercato e il compralo subito più basso?",
        a: [
          "Il compralo subito più basso è l'unità più economica in vendita adesso. Il prezzo di mercato è il prezzo tipico della parte più economica delle inserzioni, così un'asta assurda non lo sposta.",
          "I prezzi sono in oro, argento e rame, come nel gioco: 1g = 100s = 10.000c. Esempio: 12g 50s 00c sono dodici monete d'oro e mezza.",
        ],
      },
      {
        q: "Le vendite sono reali?",
        a: ["La casa d'aste mostra inserzioni, non vendite. «Volume» è la quantità in vendita. Le vendite al giorno sono una stima dalle aste che spariscono prima di poter scadere (comprate o annullate)."],
      },
      {
        q: "Fin dove arriva lo storico?",
        a: ["I prezzi giornalieri risalgono alla settimana del lancio (4 novembre 2026) e i prezzi orari iniziano il 18 novembre. Le case neutrali Blackwater iniziano più tardi."],
      },
    ],
  },
  {
    id: "indexes",
    title: "Indici e ribilanciamento",
    items: [
      {
        q: "Cos'è il GoldCandle 100?",
        a: ["Un indice dei prezzi dei 100 oggetti che muovono più oro in una casa d'aste, come un indice di borsa. Altri indici seguono erbe, minerali e barre, stoffa, cuoio, materiali da incantamento, elementali, consumabili e preparazione alle incursioni. 100 è il livello iniziale; 50 significa che il paniere costa circa la metà."],
      },
      {
        q: "Come si calcola?",
        a: ["Ogni oggetto ha un peso in base all'oro che muove al giorno, con un tetto perché nessun oggetto domini l'indice. L'indice segue la media geometrica ponderata delle variazioni di prezzo, così un prezzo che raddoppia e uno che si dimezza si annullano. I prezzi sono smussati su più ore e i picchi sono limitati."],
      },
      {
        q: "Quando cambia il paniere?",
        a: [
          "Le revisioni avvengono al reset settimanale, martedì 15:00 UTC: ogni settimana durante il lancio (10, 17 e 24 novembre), poi al primo reset di ogni mese. A gennaio, aprile, luglio e ottobre il paniere viene ricostruito dagli ultimi 14 giorni.",
          "Una revisione non muove mai il livello: lo fanno solo i prezzi. La schermata Indici elenca cosa ha aggiunto e tolto ogni revisione.",
        ],
      },
      {
        q: "Perché manca un indice nella mia casa?",
        a: ["Un indice richiede almeno 5 oggetti scambiati attivamente in quella casa."],
      },
    ],
  },
  {
    id: "flips",
    title: "Rivendite e creazioni",
    items: [
      {
        q: "Cosa conta come rivendita nella scheda Mercato?",
        a: [
          "Un oggetto che vende almeno 3 al giorno il cui compralo subito più basso è almeno il 15% sotto la sua media a 7 giorni, e la cui rivendita rende ancora almeno il 10% e 10s dopo la commissione della casa d'aste. Il prezzo di rivendita è il prezzo di mercato, mai sopra la media a 7 giorni.",
          "Esempio: compri a 12g 50s e rivendi a 15g. La commissione del 5% prende 75s, quindi ricevi 14g 25s: un profitto di 1g 75s.",
        ],
      },
      {
        q: "Quanto è la commissione della casa d'aste?",
        a: ["5% nelle case dell'Alleanza e dell'Orda, 15% nella casa neutrale Blackwater. Nessun profitto include i depositi."],
      },
      {
        q: "Come si calcola il profitto della creazione?",
        a: [
          "Il prezzo dell'oggetto dopo la commissione meno il costo dei materiali: la ricetta più economica, con ogni reagente prezzato (i reagenti dei mercanti al prezzo del mercante).",
          "Esempio: materiali 3g 20s, oggetto venduto a 4g. Dopo la commissione del 5% ricevi 3g 80s: un profitto di 60s.",
        ],
      },
      {
        q: "Il profitto è garantito?",
        a: ["No. I numeri mostrano il mercato com'è adesso. I prezzi si muovono, e altri giocatori potrebbero offrire meno di te prima che la tua asta venda."],
      },
    ],
  },
  {
    id: "alerts",
    title: "Avvisi",
    items: [
      {
        q: "Come creo un avviso di prezzo?",
        a: ["Apri il grafico di un oggetto, tocca la campanella, scegli «scende a» o «sale a» e inserisci un prezzo in oro (12,5 significa 12g 50s). L'avviso scatta una volta; riattivalo dalla scheda Avvisi."],
      },
      {
        q: "Cosa sono gli avvisi affari?",
        a: ["Nella scheda Avvisi, osserva un'intera lista: vieni avvisato quando il compralo subito più basso di un oggetto è il 20%, 30% o 50% sotto la sua media a 7 giorni, se si vende ogni giorno e risparmieresti almeno 10s. Lo stesso oggetto viene segnalato di nuovo solo dopo che il prezzo si è ripreso, e mai due volte in 12 ore."],
      },
      {
        q: "Quando vengono controllati gli avvisi?",
        a: ["Mentre l'app è aperta e, su Android, circa ogni 30 minuti in background. Il telefono decide il momento esatto e il risparmio energetico può ritardarlo. Consenti le notifiche di GoldCandle nelle impostazioni di Android."],
      },
    ],
  },
  {
    id: "app",
    title: "L'app e i tuoi dati",
    items: [
      {
        q: "Serve un account?",
        a: ["No, non c'è nessun account. Le tue liste, i tuoi avvisi e le impostazioni restano sul telefono, e disinstallare l'app li cancella."],
      },
      {
        q: "Ci sono pubblicità?",
        a: ["L'app Android mostra un piccolo banner di Google AdMob sopra la barra delle schede nelle schermate principali, mai in Impostazioni, Aiuto o nell'informativa sulla privacy. Dove la legge lo richiede, prima arriva la domanda di consenso di Google; l'informativa sulla privacy spiega cosa riceve Google. Quando Google Play lo offre, le Impostazioni hanno Rimuovi pubblicità: un pagamento e il banner sparisce. Le Impostazioni possono anche offrire un breve video, solo se scegli di guardarlo, che nasconde il banner per 24 ore."],
      },
      {
        q: "È un'app ufficiale di Blizzard?",
        a: ["No. GoldCandle è un progetto indipendente di fan, non affiliato né approvato da Blizzard Entertainment."],
      },
    ],
  },
];
