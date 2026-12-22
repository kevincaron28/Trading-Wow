import type { HelpSection } from "../help";

/** Help & FAQ in Spanish; same sections, numbers and examples as the English (src/data/help.ts). */
export const helpEs: HelpSection[] = [
  {
    id: "data",
    title: "Precios y actualización",
    items: [
      {
        q: "¿De dónde salen los precios?",
        a: ["De los datos de la casa de subastas de World of Warcraft Forever que publica Blizzard para América (US), Europa, Corea y Taiwán. América y Europa tienen 12 casas cada una (PvP, Normal, RP y RP-PvP; Alianza, Horda y Blackwater neutral); Corea y Taiwán tienen las de PvP y Normal. Los índices y resúmenes cubren América por ahora."],
      },
      {
        q: "¿Están al día?",
        a: [
          "Los datos de Blizzard cambian más o menos una vez por hora y GoldCandle los recoge cada vez. Las pantallas muestran hace cuánto se actualizaron los precios; la lista de seguimiento también indica cuándo se espera la próxima actualización. Desliza hacia abajo para actualizar.",
          "Sin conexión, ves los últimos precios guardados en tu teléfono.",
        ],
      },
      {
        q: "¿Qué son el precio de mercado y la compra inmediata más baja?",
        a: [
          "La compra inmediata más baja es la unidad más barata a la venta ahora mismo. El precio de mercado es el precio típico de la parte más barata de las ofertas, así una subasta absurda no lo mueve.",
          "Los precios están en oro, plata y cobre, como en el juego: 1g = 100s = 10.000c. Ejemplo: 12g 50s 00c son doce de oro y medio.",
        ],
      },
      {
        q: "¿Las ventas son reales?",
        a: ["La casa de subastas muestra ofertas, no ventas. «Volumen» es la cantidad en venta. Las ventas al día son una estimación a partir de subastas que desaparecen antes de poder expirar (compradas o canceladas)."],
      },
      {
        q: "¿Hasta cuándo llega el historial?",
        a: ["Los precios diarios llegan hasta la semana de lanzamiento (4 de noviembre de 2026) y los precios por hora empiezan el 18 de noviembre. Las casas neutrales Blackwater empiezan más tarde."],
      },
    ],
  },
  {
    id: "indexes",
    title: "Índices y reequilibrio",
    items: [
      {
        q: "¿Qué es el GoldCandle 100?",
        a: ["Un índice de precios de los 100 objetos que mueven más oro en una casa de subastas, como un índice bursátil. Otros índices siguen hierbas, minerales y barras, tela, cuero, materiales de encantamiento, elementales, consumibles y preparación de banda. 100 es el nivel al inicio; 50 significa que la cesta cuesta más o menos la mitad."],
      },
      {
        q: "¿Cómo se calcula?",
        a: ["Cada objeto tiene un peso según el oro que mueve al día, con un tope para que ningún objeto domine el índice. El índice se mueve con la media geométrica ponderada de los cambios de precio, así un precio que se duplica y otro que se reduce a la mitad se compensan. Los precios se suavizan durante varias horas y los picos se limitan."],
      },
      {
        q: "¿Cuándo cambia la cesta?",
        a: [
          "Las revisiones son en el reinicio semanal, martes 15:00 UTC: cada semana durante el lanzamiento (10, 17 y 24 de noviembre) y luego en el primer reinicio de cada mes. En enero, abril, julio y octubre la cesta se reconstruye con los últimos 14 días.",
          "Una revisión nunca mueve el nivel: solo lo hacen los precios. La pantalla Índices muestra lo que añadió y quitó cada revisión.",
        ],
      },
      {
        q: "¿Por qué falta un índice en mi casa?",
        a: ["Un índice necesita al menos 5 objetos negociados activamente en esa casa."],
      },
    ],
  },
  {
    id: "flips",
    title: "Reventas y fabricación",
    items: [
      {
        q: "¿Qué cuenta como reventa en la pestaña Mercado?",
        a: [
          "Un objeto que vende al menos 3 al día cuya compra inmediata más baja está al menos un 15\u00a0% por debajo de su media de 7 días, y que al revenderlo aún deja al menos un 10\u00a0% y 10s tras la comisión de la casa. El precio de reventa es el precio de mercado, nunca por encima de la media de 7 días.",
          "Ejemplo: compras a 12g 50s y revendes a 15g. La comisión del 5\u00a0% se lleva 75s, así que recibes 14g 25s: un beneficio de 1g 75s.",
        ],
      },
      {
        q: "¿Cuánto es la comisión de la casa de subastas?",
        a: ["Un 5\u00a0% en las casas de la Alianza y la Horda, un 15\u00a0% en la casa neutral Blackwater. Ningún beneficio incluye los depósitos."],
      },
      {
        q: "¿Cómo se calcula el beneficio de fabricación?",
        a: [
          "El precio del objeto tras la comisión menos el coste de sus materiales: la receta más barata, con cada componente con precio (los componentes de mercader al precio del mercader).",
          "Ejemplo: materiales 3g 20s, objeto vendido a 4g. Tras la comisión del 5\u00a0% recibes 3g 80s: un beneficio de 60s.",
        ],
      },
      {
        q: "¿El beneficio está garantizado?",
        a: ["No. Las cifras muestran el mercado tal como está ahora. Los precios se mueven, y otros jugadores pueden rebajarte antes de que se venda tu subasta."],
      },
    ],
  },
  {
    id: "alerts",
    title: "Alertas",
    items: [
      {
        q: "¿Cómo creo una alerta de precio?",
        a: ["Abre el gráfico de un objeto, toca la campana, elige «baja a» o «sube a» e introduce un precio en oro (12,5 significa 12g 50s). La alerta salta una vez; vuelve a activarla desde la pestaña Alertas."],
      },
      {
        q: "¿Qué son las alertas de chollos?",
        a: ["En la pestaña Alertas, vigila una lista de seguimiento entera: te avisamos cuando la compra inmediata más baja de un objeto está un 20\u00a0%, 30\u00a0% o 50\u00a0% por debajo de su media de 7 días, si se vende cada día y te ahorrarías al menos 10s. El mismo objeto no se vuelve a avisar hasta que su precio se recupera, y nunca dos veces en 12 horas."],
      },
      {
        q: "¿Cuándo se comprueban las alertas?",
        a: ["Mientras la app está abierta y, en Android, cada 30 minutos aproximadamente en segundo plano. El teléfono decide el momento exacto y el ahorro de batería puede retrasarlo. Permite las notificaciones de GoldCandle en los ajustes de Android."],
      },
    ],
  },
  {
    id: "app",
    title: "La app y tus datos",
    items: [
      {
        q: "¿Necesito una cuenta?",
        a: ["No, no hay cuenta. Tus listas, alertas y ajustes se quedan en tu teléfono, y desinstalar la app los borra."],
      },
      {
        q: "¿Hay anuncios?",
        a: ["La app de Android muestra un pequeño banner de Google AdMob sobre la barra de pestañas en las pantallas principales, nunca en Ajustes, Ayuda ni en la política de privacidad. Donde la ley lo exige, primero aparece la pregunta de consentimiento de Google; la política de privacidad explica qué recibe Google. Cuando Google Play lo ofrece, Ajustes tiene Quitar anuncios: un pago y el banner desaparece. Ajustes también puede ofrecer un vídeo corto, solo si decides verlo, que oculta el banner durante 24 horas."],
      },
      {
        q: "¿Es una app oficial de Blizzard?",
        a: ["No. GoldCandle es un proyecto independiente de fans, sin relación con Blizzard Entertainment ni respaldado por ella."],
      },
    ],
  },
];
