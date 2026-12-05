/**
 * The price files kept on the device so the app still shows the last prices offline (src/data/live.ts).
 *
 * Kept in IndexedDB, never in localStorage (audit M3, 3 Dec 2026): localStorage is small (about 5 MB), shared with the
 * settings, watchlists and alerts, and a full one failed silently, so one growing history file could cost a setting.
 * Here the files have their own space with a size cap: past MAX_TOTAL the least recently saved files go first, and a
 * file over MAX_FILE is not kept. Copies left in localStorage by older versions are moved here once, then removed.
 *
 * Without IndexedDB (a blocked or very old WebView) nothing is kept: the app works online as before.
 */

/** One kept file's size (characters) and when it was last saved (ms). */
export interface FileInfo { key: string; size: number; at: number }

/** Where the files live: IndexedDB in the app, a Map in tests. */
export interface FileBackend {
  get(key: string): Promise<string | null>;
  put(info: FileInfo, text: string): Promise<void>;
  remove(keys: string[]): Promise<void>;
  list(): Promise<FileInfo[]>;
}

/** Everything kept, at most (characters; a house history file is about 1.1 MB on 5 Dec 2026). */
export const MAX_TOTAL = 60_000_000;
/** One file, at most. */
export const MAX_FILE = 10_000_000;
/** The localStorage prefix older versions used (moved here, then removed). */
export const LEGACY_PREFIX = "goldline:file:";

export class OfflineFiles {
  /** Writes one after another, so two saves never evict from the same stale list. */
  private queue: Promise<void> = Promise.resolve();

  constructor(private readonly backend: Promise<FileBackend | null>, private readonly maxTotal = MAX_TOTAL, private readonly maxFile = MAX_FILE) {}

  /** Keep a file (never throws: a failed save only means no offline copy). */
  save(key: string, text: string, now = Date.now()): Promise<void> {
    if (text.length > this.maxFile) return this.queue;
    this.queue = this.queue.then(async () => {
      const db = await this.backend;
      if (!db) return;
      await db.put({ key, size: text.length, at: now }, text);
      const files = await db.list();
      let total = files.reduce((n, f) => n + f.size, 0);
      if (total <= this.maxTotal) return;
      const drop: string[] = [];
      for (const f of files.filter((f) => f.key !== key).sort((a, b) => a.at - b.at)) {
        if (total <= this.maxTotal) break;
        drop.push(f.key);
        total -= f.size;
      }
      await db.remove(drop);
    }).catch(() => undefined);
    return this.queue;
  }

  /** The newest kept copy among these keys, or null. */
  async read(...keys: string[]): Promise<string | null> {
    try {
      await this.queue;
      const db = await this.backend;
      if (!db) return null;
      const infos = new Map((await db.list()).map((f) => [f.key, f.at]));
      const newest = keys.filter((k) => infos.has(k)).sort((a, b) => infos.get(b)! - infos.get(a)!)[0];
      return newest ? await db.get(newest) : null;
    } catch {
      return null;
    }
  }
}

/** A Map backend (tests, and where IndexedDB is missing but a memory copy still helps). */
export function memoryBackend(): FileBackend & { files: Map<string, { info: FileInfo; text: string }> } {
  const files = new Map<string, { info: FileInfo; text: string }>();
  return {
    files,
    get: async (key) => files.get(key)?.text ?? null,
    put: async (info, text) => void files.set(info.key, { info, text }),
    remove: async (keys) => keys.forEach((k) => files.delete(k)),
    list: async () => [...files.values()].map((f) => f.info),
  };
}

/** Moves the files older versions kept in localStorage into the backend, then removes them from localStorage. */
export async function migrateLegacy(store: Pick<Storage, "length" | "key" | "getItem" | "removeItem"> | null, files: OfflineFiles): Promise<number> {
  if (!store) return 0;
  const keys: string[] = [];
  try {
    for (let i = 0; i < store.length; i++) {
      const k = store.key(i);
      if (k?.startsWith(LEGACY_PREFIX)) keys.push(k);
    }
  } catch {
    return 0;
  }
  for (const k of keys) {
    try {
      const text = store.getItem(k);
      // Saved as old: any file fetched from now on is newer and wins.
      if (text != null) await files.save(k.slice(LEGACY_PREFIX.length), text, 0);
      store.removeItem(k);
    } catch {
      /* ignore: the next fetch saves a fresh copy */
    }
  }
  return keys.length;
}

const DB_NAME = "goldline-offline";
const FILES = "files";
const INFO = "info";

const done = <T,>(req: IDBRequest<T>) => new Promise<T>((resolve, reject) => {
  req.onsuccess = () => resolve(req.result);
  req.onerror = () => reject(req.error);
});
const finished = (tx: IDBTransaction) => new Promise<void>((resolve, reject) => {
  tx.oncomplete = () => resolve();
  tx.onerror = tx.onabort = () => reject(tx.error);
});

/** The IndexedDB backend, or null where IndexedDB cannot be opened. Two stores: the texts, and their sizes (small, listed on each save). */
export async function indexedDbBackend(): Promise<FileBackend | null> {
  if (typeof indexedDB === "undefined") return null;
  let db: IDBDatabase;
  try {
    const open = indexedDB.open(DB_NAME, 1);
    open.onupgradeneeded = () => {
      open.result.createObjectStore(FILES);
      open.result.createObjectStore(INFO, { keyPath: "key" });
    };
    db = await done(open);
  } catch {
    return null;
  }
  return {
    async get(key) {
      const v = await done(db.transaction(FILES).objectStore(FILES).get(key));
      return typeof v === "string" ? v : null;
    },
    async put(info, text) {
      const tx = db.transaction([FILES, INFO], "readwrite");
      tx.objectStore(FILES).put(text, info.key);
      tx.objectStore(INFO).put(info);
      await finished(tx);
    },
    async remove(keys) {
      if (!keys.length) return;
      const tx = db.transaction([FILES, INFO], "readwrite");
      for (const k of keys) {
        tx.objectStore(FILES).delete(k);
        tx.objectStore(INFO).delete(k);
      }
      await finished(tx);
    },
    list: () => done(db.transaction(INFO).objectStore(INFO).getAll() as IDBRequest<FileInfo[]>),
  };
}
