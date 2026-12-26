/**
 * Short game terms (auction house categories, professions, watchlist and index names) in the languages added on
 * 17 Dec 2026, keyed by the English text. Order: German, Spanish, Brazilian Portuguese, Italian, Russian, Korean,
 * Traditional Chinese. Category and profession names follow each WoW client's own wording; English and French stay
 * where they are written in the code. A term missing here shows in English.
 */
import type { Lang } from "../i18n.ts";

type Row = [de: string, es: string, pt: string, it: string, ru: string, ko: string, zh: string];

const ROWS: Record<string, Row> = {
  // Auction house categories
  Weapons: ["Waffen", "Armas", "Armas", "Armi", "Оружие", "무기", "武器"],
  Armor: ["Rüstung", "Armadura", "Armadura", "Armature", "Доспехи", "방어구", "護甲"],
  Containers: ["Behälter", "Contenedores", "Recipientes", "Contenitori", "Сумки", "가방", "容器"],
  Consumables: ["Verbrauchbares", "Consumibles", "Consumíveis", "Consumabili", "Расходуемые", "소비용품", "消耗品"],
  "Trade Goods": ["Handwerkswaren", "Objetos comerciables", "Mercadorias", "Beni commerciali", "Хозяйственные товары", "직업용품", "商品"],
  Projectiles: ["Projektile", "Proyectiles", "Projéteis", "Proiettili", "Боеприпасы", "투사체", "彈藥"],
  Recipes: ["Rezepte", "Recetas", "Receitas", "Ricette", "Рецепты", "제조법", "配方"],
  Gems: ["Edelsteine", "Gemas", "Gemas", "Gemme", "Самоцветы", "보석", "珠寶"],
  Reagents: ["Reagenzien", "Componentes", "Reagentes", "Reagenti", "Реагенты", "재료", "材料"],
  "Quest Items": ["Questgegenstände", "Objetos de misión", "Itens de missão", "Oggetti missione", "Предметы для заданий", "퀘스트 아이템", "任務物品"],
  Miscellaneous: ["Verschiedenes", "Misceláneo", "Diversos", "Varie", "Разное", "기타", "雜項"],
  Other: ["Andere", "Otros", "Outros", "Altro", "Другое", "기타", "其他"],
  "One-Handed Axes": ["Einhandäxte", "Hachas de una mano", "Machados de uma mão", "Asce a una mano", "Одноручные топоры", "한손 도끼", "單手斧"],
  "Two-Handed Axes": ["Zweihandäxte", "Hachas de dos manos", "Machados de duas mãos", "Asce a due mani", "Двуручные топоры", "양손 도끼", "雙手斧"],
  Bows: ["Bögen", "Arcos", "Arcos", "Archi", "Луки", "활", "弓"],
  Guns: ["Schusswaffen", "Armas de fuego", "Armas de fogo", "Armi da fuoco", "Огнестрельное оружие", "총", "槍械"],
  "One-Handed Maces": ["Einhandstreitkolben", "Mazas de una mano", "Maças de uma mão", "Mazze a una mano", "Одноручное дробящее оружие", "한손 둔기", "單手錘"],
  "Two-Handed Maces": ["Zweihandstreitkolben", "Mazas de dos manos", "Maças de duas mãos", "Mazze a due mani", "Двуручное дробящее оружие", "양손 둔기", "雙手錘"],
  Polearms: ["Stangenwaffen", "Armas de asta", "Armas de haste", "Armi in asta", "Древковое оружие", "장창", "長柄武器"],
  "One-Handed Swords": ["Einhandschwerter", "Espadas de una mano", "Espadas de uma mão", "Spade a una mano", "Одноручные мечи", "한손 도검", "單手劍"],
  "Two-Handed Swords": ["Zweihandschwerter", "Espadas de dos manos", "Espadas de duas mãos", "Spade a due mani", "Двуручные мечи", "양손 도검", "雙手劍"],
  Staves: ["Stäbe", "Bastones", "Báculos", "Bastoni", "Посохи", "지팡이", "法杖"],
  "Fist Weapons": ["Faustwaffen", "Armas de puño", "Armas de punho", "Armi da pugno", "Кистевое оружие", "장착 무기", "拳套"],
  Daggers: ["Dolche", "Dagas", "Adagas", "Pugnali", "Кинжалы", "단검", "匕首"],
  Thrown: ["Wurfwaffen", "Armas arrojadizas", "Armas de arremesso", "Armi da lancio", "Метательное оружие", "투척 무기", "投擲武器"],
  Crossbows: ["Armbrüste", "Ballestas", "Bestas", "Balestre", "Арбалеты", "석궁", "弩"],
  Wands: ["Zauberstäbe", "Varitas", "Varinhas", "Bacchette", "Жезлы", "마법봉", "魔杖"],
  "Fishing Poles": ["Angelruten", "Cañas de pescar", "Varas de pescar", "Canne da pesca", "Удочки", "낚싯대", "魚竿"],
  Cloth: ["Stoff", "Tela", "Tecido", "Stoffa", "Ткань", "천", "布料"],
  Leather: ["Leder", "Cuero", "Couro", "Cuoio", "Кожа", "가죽", "皮革"],
  Mail: ["Kette", "Malla", "Malha", "Maglia", "Кольчуга", "사슬", "鎖甲"],
  Plate: ["Platte", "Placas", "Placas", "Piastre", "Латы", "판금", "鎧甲"],
  Shields: ["Schilde", "Escudos", "Escudos", "Scudi", "Щиты", "방패", "盾牌"],
  "Librams, Idols and Totems": ["Buchbände, Götzen und Totems", "Tratados, ídolos y tótems", "Incunábulos, ídolos e totens", "Libram, idoli e totem", "Манускрипты, идолы и тотемы", "성서, 우상, 토템", "聖契、塑像與圖騰"],
  "Miscellaneous (rings, necks, trinkets, shirts)": ["Verschiedenes (Ringe, Hals, Schmuck, Hemden)", "Misceláneo (anillos, cuellos, abalorios, camisas)", "Diversos (anéis, colares, berloques, camisas)", "Varie (anelli, collo, monili, camicie)", "Разное (кольца, ожерелья, аксессуары, рубашки)", "기타 (반지, 목걸이, 장신구, 속옷)", "雜項（戒指、項鍊、飾品、襯衣）"],
  Bags: ["Taschen", "Bolsas", "Bolsas", "Borse", "Сумки", "가방", "背包"],
  "Soul Bags": ["Seelentaschen", "Bolsas de almas", "Bolsas de almas", "Borse delle anime", "Сумки для осколков душ", "영혼의 가방", "靈魂碎片包"],
  "Herb Bags": ["Kräutertaschen", "Bolsas de hierbas", "Bolsas de ervas", "Borse per erbe", "Сумки травника", "약초 가방", "草藥包"],
  "Enchanting Bags": ["Verzauberertaschen", "Bolsas de encantamiento", "Bolsas de encantamento", "Borse da incantatore", "Сумки зачаровывателя", "마법부여 가방", "附魔包"],
  "Other bags": ["Andere Taschen", "Otras bolsas", "Outras bolsas", "Altre borse", "Другие сумки", "기타 가방", "其他背包"],
  "Quivers and Ammo Pouches": ["Köcher und Munitionsbeutel", "Carcajes y bolsas de munición", "Aljavas e bolsas de munição", "Faretre e borse per munizioni", "Колчаны и подсумки", "화살통과 탄약 주머니", "箭袋與彈藥包"],
  Potions: ["Tränke", "Pociones", "Poções", "Pozioni", "Зелья", "물약", "藥水"],
  Elixirs: ["Elixiere", "Elixires", "Elixires", "Elisir", "Эликсиры", "비약", "藥劑"],
  Flasks: ["Fläschchen", "Frascos", "Frascos", "Tonici", "Настойки", "영약", "精煉藥劑"],
  Scrolls: ["Schriftrollen", "Pergaminos", "Pergaminhos", "Pergamene", "Свитки", "두루마리", "卷軸"],
  "Food & Drink": ["Essen & Trinken", "Comida y bebida", "Comida e bebida", "Cibi e bevande", "Еда и напитки", "음식과 음료", "食物和飲料"],
  "Item Enhancements": ["Gegenstandsverbesserungen", "Mejoras de objeto", "Melhorias de item", "Potenziamenti", "Улучшения предметов", "아이템 강화", "物品強化"],
  Bandages: ["Verbände", "Vendas", "Ataduras", "Bende", "Бинты", "붕대", "繃帶"],
  "Metal & Stone": ["Metall & Stein", "Metal y piedra", "Metal e pedra", "Metalli e pietre", "Металл и камень", "광물", "金屬與石頭"],
  Herbs: ["Kräuter", "Hierbas", "Ervas", "Erbe", "Травы", "약초", "草藥"],
  Enchanting: ["Verzauberkunst", "Encantamiento", "Encantamento", "Incantamento", "Наложение чар", "마법부여", "附魔"],
  Elemental: ["Elementar", "Elemental", "Elemental", "Elementali", "Стихии", "원소", "元素"],
  Meat: ["Fleisch", "Carne", "Carne", "Carne", "Мясо", "고기", "肉類"],
  "Parts and Devices": ["Teile und Geräte", "Piezas y artefactos", "Peças e dispositivos", "Parti e congegni", "Детали и устройства", "부품과 장치", "零件與裝置"],
  Arrows: ["Pfeile", "Flechas", "Flechas", "Frecce", "Стрелы", "화살", "箭"],
  Bullets: ["Kugeln", "Balas", "Balas", "Proiettili", "Пули", "탄환", "子彈"],
  Books: ["Bücher", "Libros", "Livros", "Libri", "Книги", "책", "書籍"],
  "Class reagents": ["Klassenreagenzien", "Componentes de clase", "Reagentes de classe", "Reagenti di classe", "Классовые реагенты", "직업 재료", "職業材料"],
  Keys: ["Schlüssel", "Llaves", "Chaves", "Chiavi", "Ключи", "열쇠", "鑰匙"],
  Junk: ["Plunder", "Chatarra", "Sucata", "Cianfrusaglie", "Хлам", "잡동사니", "垃圾"],
  Pets: ["Haustiere", "Mascotas", "Mascotes", "Mascotte", "Питомцы", "애완동물", "寵物"],
  Holiday: ["Feiertage", "Festividades", "Feriados", "Festività", "Праздники", "축제", "節日"],
  Mounts: ["Reittiere", "Monturas", "Montarias", "Cavalcature", "Транспорт", "탈것", "坐騎"],
  // Professions
  Alchemy: ["Alchemie", "Alquimia", "Alquimia", "Alchimia", "Алхимия", "연금술", "鍊金術"],
  Blacksmithing: ["Schmiedekunst", "Herrería", "Ferraria", "Forgiatura", "Кузнечное дело", "대장기술", "鍛造"],
  Cooking: ["Kochkunst", "Cocina", "Culinária", "Cucina", "Кулинария", "요리", "烹飪"],
  Engineering: ["Ingenieurskunst", "Ingeniería", "Engenharia", "Ingegneria", "Инженерное дело", "기계공학", "工程學"],
  "First Aid": ["Erste Hilfe", "Primeros auxilios", "Primeiros Socorros", "Primo soccorso", "Первая помощь", "응급치료", "急救"],
  Fishing: ["Angeln", "Pesca", "Pesca", "Pesca", "Рыбная ловля", "낚시", "釣魚"],
  Herbalism: ["Kräuterkunde", "Herboristería", "Herborismo", "Erbalismo", "Травничество", "약초채집", "草藥學"],
  Leatherworking: ["Lederverarbeitung", "Peletería", "Couraria", "Conciatura", "Кожевничество", "가죽세공", "製皮"],
  Mining: ["Bergbau", "Minería", "Mineração", "Estrazione", "Горное дело", "채광", "採礦"],
  Skinning: ["Kürschnerei", "Desuello", "Esfolamento", "Scuoiatura", "Снятие шкур", "무두질", "剝皮"],
  Tailoring: ["Schneiderei", "Sastrería", "Alfaiataria", "Sartoria", "Портняжное дело", "재봉술", "裁縫"],
  // Built-in watchlists and material groups
  Flipping: ["Weiterverkauf", "Reventa", "Revenda", "Rivendita", "Перепродажа", "되팔기", "轉賣"],
  "Alchemy & Herbalism": ["Alchemie & Kräuterkunde", "Alquimia y herboristería", "Alquimia e herborismo", "Alchimia ed erbalismo", "Алхимия и травничество", "연금술과 약초채집", "鍊金術與草藥學"],
  "Mining & Blacksmithing": ["Bergbau & Schmiedekunst", "Minería y herrería", "Mineração e ferraria", "Estrazione e forgiatura", "Горное и кузнечное дело", "채광과 대장기술", "採礦與鍛造"],
  "Leatherworking & Skinning": ["Lederverarbeitung & Kürschnerei", "Peletería y desuello", "Couraria e esfolamento", "Conciatura e scuoiatura", "Кожевничество и снятие шкур", "가죽세공과 무두질", "製皮與剝皮"],
  Elementals: ["Elementare", "Elementales", "Elementais", "Elementali", "Стихии", "원소", "元素"],
  "Cooking & Fishing": ["Kochkunst & Angeln", "Cocina y pesca", "Culinária e pesca", "Cucina e pesca", "Кулинария и рыбная ловля", "요리와 낚시", "烹飪與釣魚"],
  "Raid consumables": ["Schlachtzugsverbrauchsgüter", "Consumibles de banda", "Consumíveis de raide", "Consumabili da incursione", "Расходники для рейда", "공격대 소비용품", "團隊副本消耗品"],
  "Crates & writs": ["Kisten & Aufträge", "Cajas y órdenes", "Caixotes e ordens", "Casse e ordini", "Ящики и заказы", "상자와 주문서", "箱子與訂單"],
  "Camp & stations": ["Lager & Stationen", "Campamento y estaciones", "Acampamento e estações", "Accampamento e stazioni", "Лагерь и станки", "야영지와 작업대", "營地與工作站"],
  "Collector looks": ["Sammler-Looks", "Apariencias de colección", "Visuais de colecionador", "Aspetti da collezione", "Облики для коллекции", "수집용 외형", "收藏外觀"],
  "Metal & stone": ["Metall & Stein", "Metal y piedra", "Metal e pedra", "Metalli e pietre", "Металл и камень", "광물", "金屬與石頭"],
  Parts: ["Teile", "Piezas", "Peças", "Parti", "Детали", "부품", "零件"],
  "Potions & flasks": ["Tränke & Fläschchen", "Pociones y frascos", "Poções e frascos", "Pozioni e tonici", "Зелья и настойки", "물약과 영약", "藥水與精煉藥劑"],
  Gear: ["Ausrüstung", "Equipo", "Equipamento", "Equipaggiamento", "Снаряжение", "장비", "裝備"],
};

const ORDER: readonly Lang[] = ["de", "es", "pt", "it", "ru", "ko", "zh"];

/** The English term with its French and every language above, ready for `loc()`. */
export function term(en: string, fr: string): { en: string; fr: string } & Partial<Record<Lang, string>> {
  const row = ROWS[en];
  const out: { en: string; fr: string } & Partial<Record<Lang, string>> = { en, fr };
  if (row) ORDER.forEach((l, i) => (out[l] = row[i]!));
  return out;
}

/** True when every language has the term (tests). */
export const hasTerm = (en: string): boolean => en in ROWS;
