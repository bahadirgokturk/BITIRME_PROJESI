// Bildirim formunun kurallari (docs/UI_GUIDE.md bolum 5.1). Degerler backend ile ayni
// (backend/app/core/constants.py); burada denetlemek kullaniciyi sunucu cevabini beklemekten kurtarir,
// son karar yine backend'indir.
export const DESCRIPTION_MIN_LENGTH = 10; // CASE_DESCRIPTION_MIN_LENGTH
export const DESCRIPTION_MAX_LENGTH = 2000; // CASE_DESCRIPTION_MAX_LENGTH
export const REPORT_MAX_FILES = 5; // MAX_ATTACHMENTS_PER_CASE

const BYTES_PER_MB = 1024 * 1024;
const PHOTO_MAX_MB = 10; // MAX_UPLOAD_MB_DEFAULT
const VIDEO_MAX_MB = 50; // MAX_VIDEO_MB_DEFAULT (30 sn siniri dosyanin icinde; yalniz backend denetler)

const PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];
const VIDEO_TYPES = ["video/mp4", "video/quicktime"];
export const REPORT_FILE_ACCEPT = [...PHOTO_TYPES, ...VIDEO_TYPES].join(",");

export function descriptionProblem(text: string): string | null {
  const length = text.trim().length;
  if (length < DESCRIPTION_MIN_LENGTH) {
    return `Açıklama en az ${DESCRIPTION_MIN_LENGTH} karakter olmalı.`;
  }
  if (length > DESCRIPTION_MAX_LENGTH) {
    return `Açıklama en fazla ${DESCRIPTION_MAX_LENGTH} karakter olabilir.`;
  }
  return null;
}

export function isVideo(file: Pick<File, "type">): boolean {
  return VIDEO_TYPES.includes(file.type);
}

// Dosya sunucuya gonderilmeden denetlenir: buyuk dosyayi telefondan yukleyip reddedilmesini beklemek yavas
export function fileProblem(file: Pick<File, "type" | "size">): string | null {
  if (!PHOTO_TYPES.includes(file.type) && !isVideo(file)) {
    return "Yalnız JPG, PNG, WEBP fotoğraf ya da MP4, MOV video eklenebilir.";
  }
  if (isVideo(file)) {
    return file.size > VIDEO_MAX_MB * BYTES_PER_MB ? `Video en fazla ${VIDEO_MAX_MB} MB olabilir.` : null;
  }
  return file.size > PHOTO_MAX_MB * BYTES_PER_MB ? `Fotoğraf en fazla ${PHOTO_MAX_MB} MB olabilir.` : null;
}

export interface FileSelection {
  files: File[];
  problem: string | null;
}

// Secilen dosyalari listeye ekler; kullanilamayan dosya atlanir ve ilk sorun bildirilir.
// limit: bildirimde zaten dosya varsa kalan yer
export function addFiles(current: File[], picked: File[], limit = REPORT_MAX_FILES): FileSelection {
  const usable = picked.filter((file) => fileProblem(file) === null);
  const rejected = picked.find((file) => fileProblem(file) !== null);
  const files = [...current, ...usable].slice(0, limit);
  if (current.length + usable.length > limit) {
    return { files, problem: `En fazla ${REPORT_MAX_FILES} dosya eklenebilir.` };
  }
  return { files, problem: rejected ? fileProblem(rejected) : null };
}

// Konum aramasi (docs/UI_GUIDE.md bolum 5.1). Backend'in normalize kurali ile ayni mantik
// (backend/app/agents/text.py): kucuk harf, Turkce harfler sadelesir, noktalama bosluk olur.
// Sonuc kutusu bu kadar satir yuksekliginde; tum eslesenler listededir, gerisi kaydirilarak gorulur
export const LOCATION_VISIBLE_ROWS = 3;

// Kutunun altindaki not: liste kaydiriliyorsa kac konum oldugu; hepsi sigiyorsa not yok
export function locationCountHint(count: number): string | null {
  return count > LOCATION_VISIBLE_ROWS ? `${count} konum · kaydırın ya da arayın` : null;
}

const TURKISH_FOLD: Readonly<Record<string, string>> = { ç: "c", ğ: "g", ı: "i", ö: "o", ş: "s", ü: "u" };

function fold(text: string): string {
  return text
    .toLocaleLowerCase("tr-TR")
    .replace(/[çğıöşü]/g, (letter) => TURKISH_FOLD[letter] ?? letter)
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

interface SearchableLocation {
  name: string;
  code: string;
  aliases: string[];
}

// Tam kelime, kelime basi ve kelime ici eslesmenin puani: "e blok koridor" yazinca once E Blok gelir
const EXACT_WORD_SCORE = 2;
const WORD_START_SCORE = 1;

function wordScore(word: string, tokens: readonly string[]): number {
  if (tokens.includes(word)) {
    return EXACT_WORD_SCORE;
  }
  return tokens.some((token) => token.startsWith(word)) ? WORD_START_SCORE : 0;
}

// Aramadaki her kelime konumun adinda, kodunda ya da takma adlarinda gecmeli ("b2 wc").
// En iyi eslesen basta; puani esit olanlar gelen sirada kalir
export function searchLocations<T extends SearchableLocation>(locations: readonly T[], query: string): T[] {
  const words = fold(query).split(" ").filter(Boolean);
  return locations
    .map((location) => ({ location, text: fold([location.name, location.code, ...location.aliases].join(" ")) }))
    .filter(({ text }) => words.every((word) => text.includes(word)))
    .map(({ location, text }) => {
      const tokens = text.split(" ");
      return { location, score: words.reduce((sum, word) => sum + wordScore(word, tokens), 0) };
    })
    .sort((a, b) => b.score - a.score)
    .map(({ location }) => location);
}

// QR adresindeki ?location= degeri: yalniz pozitif tam sayi kabul edilir, gerisi "bulunamadi" sayilir
const POSITIVE_INTEGER = /^[1-9]\d*$/;

export function qrLocationId(param: string | undefined): number | null {
  return param !== undefined && POSITIVE_INTEGER.test(param) ? Number(param) : null;
}
