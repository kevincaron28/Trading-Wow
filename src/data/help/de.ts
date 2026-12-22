import type { HelpSection } from "../help";

/** Help & FAQ in German; same sections, numbers and examples as the English (src/data/help.ts). */
export const helpDe: HelpSection[] = [
  {
    id: "data",
    title: "Preise und Aktualität",
    items: [
      {
        q: "Woher kommen die Preise?",
        a: ["Aus Blizzards Auktionshausdaten für World of Warcraft Forever, für Amerika (US), Europa, Korea und Taiwan. Amerika und Europa haben je 12 Häuser (PvP, Normal, RP und RP-PvP; Allianz, Horde und das neutrale Blackwater); Korea und Taiwan haben die PvP- und Normal-Häuser. Indizes und Rückblicke gibt es vorerst nur für Amerika."],
      },
      {
        q: "Wie aktuell sind sie?",
        a: [
          "Blizzards Daten ändern sich etwa einmal pro Stunde, und GoldCandle erfasst sie jedes Mal. Die Bildschirme zeigen, wie lange die Preise her sind; die Merkliste zeigt außerdem, wann das nächste Update erwartet wird. Zum Aktualisieren nach unten ziehen.",
          "Ohne Verbindung siehst du die letzten auf deinem Telefon gespeicherten Preise.",
        ],
      },
      {
        q: "Was sind Marktpreis und niedrigster Sofortkauf?",
        a: [
          "Der niedrigste Sofortkauf ist die günstigste Einheit, die gerade angeboten wird. Der Marktpreis ist der typische Preis des günstigsten Teils der Angebote, damit eine absurde Auktion ihn nicht bewegt.",
          "Preise sind wie im Spiel in Gold, Silber und Kupfer: 1g = 100s = 10.000c. Beispiel: 12g 50s 00c sind zwölfeinhalb Gold.",
        ],
      },
      {
        q: "Sind die Verkäufe echt?",
        a: ["Das Auktionshaus zeigt Angebote, keine Verkäufe. „Volumen“ ist die angebotene Menge. Verkäufe pro Tag sind eine Schätzung aus Auktionen, die verschwinden, bevor sie ablaufen konnten (gekauft oder abgebrochen)."],
      },
      {
        q: "Wie weit reicht der Verlauf zurück?",
        a: ["Tagespreise reichen bis zur Launchwoche (4. November 2026) zurück, Stundenpreise beginnen am 18. November. Die neutralen Blackwater-Häuser starten später."],
      },
    ],
  },
  {
    id: "indexes",
    title: "Indizes und Neugewichtung",
    items: [
      {
        q: "Was ist der GoldCandle 100?",
        a: ["Ein Preisindex der 100 Gegenstände, mit denen in einem Auktionshaus am meisten Gold umgesetzt wird, ähnlich wie ein Aktienindex. Andere Indizes folgen Kräutern, Erzen und Barren, Stoff, Leder, Verzauberungsmaterialien, Elementaren, Verbrauchsgütern und Schlachtzugsvorbereitung. 100 ist der Stand zu Beginn; 50 heißt, der Korb kostet etwa halb so viel."],
      },
      {
        q: "Wie wird er berechnet?",
        a: ["Jeder Gegenstand hat ein Gewicht nach dem Gold, das er pro Tag umsetzt, mit einer Obergrenze, damit kein einzelner Gegenstand den Index beherrscht. Der Index bewegt sich mit dem gewichteten geometrischen Mittel der Preisänderungen, sodass sich ein verdoppelter und ein halbierter Preis aufheben. Preise werden über mehrere Stunden geglättet und Ausreißer begrenzt."],
      },
      {
        q: "Wann ändert sich der Korb?",
        a: [
          "Überprüfungen finden beim wöchentlichen Reset statt, Dienstag 15:00 UTC: in den Launchwochen jede Woche (10., 17. und 24. November), danach beim ersten Reset jedes Monats. Im Januar, April, Juli und Oktober wird der Korb aus den letzten 14 Tagen neu gebaut.",
          "Eine Überprüfung bewegt den Stand nie: Das tun nur die Preise. Der Bildschirm Indizes listet, was jede Überprüfung hinzugefügt und entfernt hat.",
        ],
      },
      {
        q: "Warum fehlt in meinem Haus ein Index?",
        a: ["Ein Index braucht in diesem Haus mindestens 5 aktiv gehandelte Gegenstände."],
      },
    ],
  },
  {
    id: "flips",
    title: "Flips und Herstellung",
    items: [
      {
        q: "Was zählt im Markt-Tab als Flip?",
        a: [
          "Ein Gegenstand, der sich mindestens 3-mal pro Tag verkauft und dessen niedrigster Sofortkauf mindestens 15\u00a0% unter seinem 7-Tage-Schnitt liegt, wobei der Weiterverkauf nach der Auktionshausgebühr noch mindestens 10\u00a0% und 10s einbringt. Der Weiterverkaufspreis ist der Marktpreis, nie über dem 7-Tage-Schnitt.",
          "Beispiel: Kauf für 12g 50s, Weiterverkauf für 15g. Die Gebühr von 5\u00a0% nimmt 75s, du erhältst also 14g 25s: 1g 75s Gewinn.",
        ],
      },
      {
        q: "Wie hoch ist die Auktionshausgebühr?",
        a: ["5\u00a0% in den Häusern der Allianz und der Horde, 15\u00a0% im neutralen Blackwater-Haus. Anzahlungen sind in keinem Gewinn enthalten."],
      },
      {
        q: "Wie wird der Herstellungsgewinn berechnet?",
        a: [
          "Der Preis des Gegenstands nach der Gebühr minus die Kosten seiner Materialien: das günstigste Rezept, jedes Reagenz bepreist (Händlerreagenzien zum Händlerpreis).",
          "Beispiel: Materialien 3g 20s, Gegenstand verkauft für 4g. Nach der Gebühr von 5\u00a0% erhältst du 3g 80s: 60s Gewinn.",
        ],
      },
      {
        q: "Ist der Gewinn garantiert?",
        a: ["Nein. Die Zahlen zeigen den Markt, wie er jetzt ist. Preise bewegen sich, und andere Spieler unterbieten dich vielleicht, bevor deine Auktion verkauft ist."],
      },
    ],
  },
  {
    id: "alerts",
    title: "Alarme",
    items: [
      {
        q: "Wie erstelle ich einen Preisalarm?",
        a: ["Öffne den Chart eines Gegenstands, tippe auf die Glocke, wähle „fällt auf“ oder „steigt auf“ und gib einen Preis in Gold ein (12,5 bedeutet 12g 50s). Der Alarm löst einmal aus; schalte ihn im Tab Alarme wieder ein."],
      },
      {
        q: "Was sind Schnäppchen-Alarme?",
        a: ["Beobachte im Tab Alarme eine ganze Merkliste: Du wirst benachrichtigt, wenn der niedrigste Sofortkauf eines Gegenstands 20\u00a0%, 30\u00a0% oder 50\u00a0% unter seinem 7-Tage-Schnitt liegt, sofern er sich jeden Tag verkauft und du mindestens 10s sparst. Derselbe Gegenstand wird erst wieder gemeldet, wenn sich sein Preis erholt hat, und nie zweimal innerhalb von 12 Stunden."],
      },
      {
        q: "Wann werden Alarme geprüft?",
        a: ["Solange die App offen ist, und auf Android etwa alle 30 Minuten im Hintergrund. Das Telefon bestimmt den genauen Zeitpunkt, und Energiesparmodi können ihn verzögern. Erlaube Benachrichtigungen für GoldCandle in den Android-Einstellungen."],
      },
    ],
  },
  {
    id: "app",
    title: "Die App und deine Daten",
    items: [
      {
        q: "Brauche ich ein Konto?",
        a: ["Nein, es gibt kein Konto. Deine Listen, Alarme und Einstellungen bleiben auf deinem Telefon, und beim Deinstallieren der App werden sie gelöscht."],
      },
      {
        q: "Gibt es Werbung?",
        a: ["Die Android-App zeigt ein kleines Banner von Google AdMob über der Tab-Leiste auf den Hauptbildschirmen, nie in Einstellungen, Hilfe oder Datenschutzerklärung. Wo das Gesetz es verlangt, kommt zuerst Googles Einwilligungsfrage; die Datenschutzerklärung erklärt, was Google erhält. Wenn Google Play es anbietet, gibt es in den Einstellungen Werbung entfernen: eine Zahlung und das Banner ist weg. Die Einstellungen können auch ein kurzes Video anbieten, nur wenn du es ansehen willst, das das Banner 24 Stunden lang ausblendet."],
      },
      {
        q: "Ist das eine offizielle Blizzard-App?",
        a: ["Nein. GoldCandle ist ein unabhängiges Fanprojekt, nicht mit Blizzard Entertainment verbunden oder von ihm unterstützt."],
      },
    ],
  },
];
