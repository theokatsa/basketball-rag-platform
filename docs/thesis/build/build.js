// Builds the Greek thesis (.docx) from the markdown chapters in ../el/.
// Usage: node build.js   ->  ../Diplomatiki-Ergasia.docx   (set OUT to write elsewhere)
// Mini-format of the chapters:
//   # Title         chapter (new page, numbered N)        ## / ###  numbered subsections
//   **bold**  *italic*  `code`  [@key] (IEEE number by first appearance, entries in refs.txt)
//   - item / 1. item lists;  | pipe | tables | followed by "Πίνακας: caption";  ![caption](figures/x.png)
//   $$ formula $$ on its own line (centered)
// 00-perilipsi.md holds the front matter: # Περίληψη, # Abstract, # Ευχαριστίες.
const fs = require('fs');
const path = require('path');
const d = require('docx');
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, Table, TableRow, TableCell, WidthType,
  BorderStyle, ShadingType, ImageRun, PageBreak, TableOfContents, Footer, PageNumber, NumberFormat, LevelFormat,
  VerticalAlign, TabStopType, SectionType,
} = d;

const EL = path.join(__dirname, '..', 'el');
const OUT = process.env.OUT || path.join(__dirname, '..', 'Diplomatiki-Ergasia.docx');

// ---------- look ----------
const BODY = 'Georgia', HEAD = 'Calibri', MONO = 'Consolas', MATH = 'Cambria Math';
const BLUE = '1F3864', MID = '2E5597', GREY = '44546A';
const PAGE_W = 11906, PAGE_H = 16838, MARGIN_LR = 1300, MARGIN_TB = 1440;
const CONTENT_W = PAGE_W - 2 * MARGIN_LR; // dxa
const CONTENT_PX = Math.floor(CONTENT_W / 1440 * 96);

// ---------- title-page details (placeholders for the author to fill in) ----------
const META = {
  university: 'ΠΑΝΕΠΙΣΤΗΜΙΟ ΠΑΤΡΩΝ',
  school: 'ΠΟΛΥΤΕΧΝΙΚΗ ΣΧΟΛΗ',
  department: 'ΤΜΗΜΑ ΜΗΧΑΝΙΚΩΝ ΗΛΕΚΤΡΟΝΙΚΩΝ ΥΠΟΛΟΓΙΣΤΩΝ ΚΑΙ ΠΛΗΡΟΦΟΡΙΚΗΣ',
  titleEl: 'Σχεδιασμός και Υλοποίηση Πλατφόρμας Sports Analytics με Χρήση Retrieval-Augmented Generation (RAG) και Vector Databases',
  titleEn: 'Design and Implementation of a Sports Analytics Platform using Retrieval-Augmented Generation (RAG) and Vector Databases',
  author: '[Ονοματεπώνυμο Φοιτητή]',
  am: '[Α.Μ.]',
  supervisor: '[Ονοματεπώνυμο, βαθμίδα Επιβλέποντος]',
  cosupervisor: '[Ονοματεπώνυμο, βαθμίδα Συνεπιβλέποντος]',
  committee: ['[Ονοματεπώνυμο, βαθμίδα – Επιβλέπων]', '[Ονοματεπώνυμο, βαθμίδα – Μέλος]', '[Ονοματεπώνυμο, βαθμίδα – Μέλος]'],
  place: 'ΠΑΤΡΑ',
  date: '[ΜΗΝΑΣ ΕΤΟΣ]',
  year: '[Έτος]',
};

// ---------- references ----------
const REFS = {};
for (const line of fs.readFileSync(path.join(EL, 'refs.txt'), 'utf8').split(/\r?\n/)) {
  if (!line.trim() || line.startsWith('#')) continue;
  const i = line.indexOf('|');
  REFS[line.slice(0, i).trim()] = line.slice(i + 1).trim();
}
const citeOrder = [];
function citeNo(key) {
  if (!REFS[key]) throw new Error('Unknown reference key: ' + key);
  let n = citeOrder.indexOf(key);
  if (n < 0) { citeOrder.push(key); n = citeOrder.length - 1; }
  return n + 1;
}

// ---------- inline markup ----------
function runs(text, base = {}) {
  // citations first: [@a] or [@a; @b]
  text = text.replace(/\[@([a-z0-9_]+)\]/g, (_, k) => `[${citeNo(k)}]`);
  const out = [];
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[0];
    if (t.startsWith('**')) out.push(new TextRun({ text: t.slice(2, -2), bold: true, ...base }));
    else if (t.startsWith('`')) out.push(new TextRun({ text: t.slice(1, -1), font: MONO, size: (base.size || 22) - 2, ...(base.color ? { color: base.color } : {}), ...(base.bold ? { bold: true } : {}) }));
    else out.push(new TextRun({ text: t.slice(1, -1), italics: true, ...base }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}

const para = (text, opts = {}) => new Paragraph({ style: 'Body', children: runs(text), ...opts });

// ---------- images ----------
function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20), data: b };
}

// ---------- tables ----------
function cellText(s) { return s.replace(/\*\*/g, '').replace(/[*`]/g, ''); }
function makeTable(rows) {
  const n = rows[0].length;
  const len = Array.from({ length: n }, (_, c) => Math.max(...rows.map((r) => Math.min(cellText(r[c] || '').length, 60))) + 4);
  const sum = len.reduce((a, b) => a + b, 0);
  const widths = len.map((l) => Math.max(900, Math.round(CONTENT_W * l / sum)));
  const scale = CONTENT_W / widths.reduce((a, b) => a + b, 0);
  for (let i = 0; i < n; i++) widths[i] = Math.floor(widths[i] * scale);
  widths[n - 1] += CONTENT_W - widths.reduce((a, b) => a + b, 0);
  const border = { style: BorderStyle.SINGLE, size: 4, color: 'B4C6E7' };
  const borders = { top: border, bottom: border, left: border, right: border };
  return new Table({
    width: { size: CONTENT_W, type: WidthType.DXA },
    columnWidths: widths,
    rows: rows.map((r, ri) => new TableRow({
      tableHeader: ri === 0,
      cantSplit: true,
      children: widths.map((w, c) => new TableCell({
        width: { size: w, type: WidthType.DXA },
        borders,
        verticalAlign: VerticalAlign.CENTER,
        margins: { top: 60, bottom: 60, left: 100, right: 100 },
        shading: ri === 0 ? { type: ShadingType.CLEAR, color: 'auto', fill: MID } : (ri % 2 === 0 ? { type: ShadingType.CLEAR, color: 'auto', fill: 'EEF3FA' } : undefined),
        children: [new Paragraph({
          style: 'TableText',
          alignment: c === 0 ? AlignmentType.LEFT : AlignmentType.CENTER,
          children: runs((r[c] || '').trim(), ri === 0 ? { bold: true, color: 'FFFFFF', size: 19 } : { size: 19 }),
        })],
      })),
    })),
  });
}

// ---------- chapters ----------
function splitRow(line) { return line.trim().replace(/^\|/, '').replace(/\|$/, '').split('|'); }

let figCount = 0, tabCount = 0;
const figures = [], tables = [];
function chapterBlocks(file, chapterNo, front, text) {
  const lines = (text ?? fs.readFileSync(path.join(EL, file), 'utf8')).split(/\r?\n/);
  const out = [];
  let h2 = 0, h3 = 0, firstHeading = true;
  let listKind = null, listInstance = 0;
  figCount = 0; tabCount = 0;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (!/^(- |\d+\. )/.test(line)) listKind = null;
    if (!line.trim()) continue;
    let m;
    if ((m = line.match(/^# (.+)/))) {
      if (front) {
        out.push(new Paragraph({ style: 'FrontTitle', pageBreakBefore: !firstHeading, children: [new TextRun(m[1])] }));
      } else {
        out.push(new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: chapterNo > 1, children: [new TextRun(`${chapterNo}  ${m[1]}`)] }));
      }
      firstHeading = false;
      continue;
    }
    if ((m = line.match(/^## (.+)/))) { h2++; h3 = 0; out.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(`${chapterNo}.${h2}  ${m[1]}`)] })); continue; }
    if ((m = line.match(/^### (.+)/))) { h3++; out.push(new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(`${chapterNo}.${h2}.${h3}  ${m[1]}`)] })); continue; }
    if ((m = line.match(/^!\[(.+)\]\((.+)\)/))) {
      figCount++;
      const img = pngSize(path.join(EL, m[2]));
      let w = CONTENT_PX, h = Math.round(img.h * w / img.w);
      const maxH = 560;
      if (h > maxH) { w = Math.round(w * maxH / h); h = maxH; }
      out.push(new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 200, after: 60 }, children: [new ImageRun({ type: 'png', data: img.data, transformation: { width: w, height: h }, altText: { title: m[1], description: m[1], name: path.basename(m[2]) } })] }));
      const label = `Εικόνα ${chapterNo}.${figCount}: `;
      out.push(new Paragraph({ style: 'FigureCaption', children: [new TextRun({ text: label, bold: true }), ...runs(m[1])] }));
      figures.push(label + m[1]);
      continue;
    }
    if (line.startsWith('|')) {
      const rows = [];
      while (i < lines.length && lines[i].startsWith('|')) {
        if (!/^\|[\s:|-]+\|$/.test(lines[i].trim())) rows.push(splitRow(lines[i]));
        i++;
      }
      while (i < lines.length && !lines[i].trim()) i++;
      tabCount++;
      const cap = (lines[i] || '').match(/^Πίνακας: (.+)/);
      if (!cap) { console.warn(`${file}: table ${tabCount} has no caption`); i--; }
      const label = `Πίνακας ${chapterNo}.${tabCount}: `;
      // caption above the table, kept on the same page as its first rows
      if (cap) {
        out.push(new Paragraph({ style: 'TableCaption', keepNext: true, children: [new TextRun({ text: label, bold: true }), ...runs(cap[1])] }));
        tables.push(label + cap[1]);
      }
      out.push(makeTable(rows));
      out.push(new Paragraph({ spacing: { before: 0, after: 120 }, children: [] }));
      continue;
    }
    if ((m = line.match(/^\$\$(.+)\$\$\s*$/))) {
      out.push(new Paragraph({ style: 'Formula', children: [new TextRun({ text: m[1].trim(), font: MATH })] }));
      continue;
    }
    if ((m = line.match(/^- (.+)/))) {
      out.push(new Paragraph({ style: 'Body', numbering: { reference: 'bullets', level: 0 }, spacing: { after: 60 }, children: runs(m[1]) }));
      continue;
    }
    if ((m = line.match(/^\d+\. (.+)/))) {
      if (listKind !== 'num') { listKind = 'num'; listInstance++; }
      out.push(new Paragraph({ style: 'Body', numbering: { reference: 'numbers', level: 0, instance: listInstance + chapterNo * 100 }, spacing: { after: 60 }, children: runs(m[1]) }));
      listKind = 'num';
      continue;
    }
    out.push(para(line));
  }
  return out;
}

// ---------- front pages ----------
const center = (text, o = {}) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: o.after ?? 120, before: o.before ?? 0 }, children: [new TextRun({ text, font: HEAD, size: o.size || 24, bold: o.bold, color: o.color || '000000', italics: o.italics })] });

function titlePage() {
  return [
    center(META.university, { size: 28, bold: true, color: BLUE }),
    center(META.school, { size: 24, bold: true, color: BLUE }),
    center(META.department, { size: 22, bold: true, color: BLUE, after: 1400 }),
    center('ΔΙΠΛΩΜΑΤΙΚΗ ΕΡΓΑΣΙΑ', { size: 30, bold: true, after: 600 }),
    center(META.titleEl, { size: 32, bold: true, color: BLUE, after: 300 }),
    center(META.titleEn, { size: 24, italics: true, color: GREY, after: 1200 }),
    center(META.author, { size: 26, bold: true, after: 60 }),
    center('Α.Μ.: ' + META.am, { size: 22, after: 900 }),
    center('Επιβλέπων: ' + META.supervisor, { size: 22, after: 60 }),
    center('Συνεπιβλέπων: ' + META.cosupervisor, { size: 22, after: 1600 }),
    center(`${META.place}  –  ${META.date}`, { size: 22, bold: true }),
  ];
}

function committeePage() {
  const p = (t, o = {}) => new Paragraph({ style: 'Body', alignment: o.center ? AlignmentType.CENTER : AlignmentType.JUSTIFIED, spacing: { after: o.after ?? 160 }, children: runs(t) });
  return [
    new Paragraph({ children: [new PageBreak()] }),
    new Paragraph({ style: 'FrontTitle', children: [new TextRun('Πιστοποίηση')] }),
    p(`Πιστοποιείται ότι η διπλωματική εργασία με θέμα`),
    p(`«${META.titleEl}»`, { center: true }),
    p(`του φοιτητή του Τμήματος Μηχανικών Η/Υ και Πληροφορικής`),
    p(`${META.author} (Α.Μ.: ${META.am})`, { center: true }),
    p(`παρουσιάστηκε δημόσια και εξετάστηκε στο Τμήμα Μηχανικών Η/Υ και Πληροφορικής στις [ΗΗ/ΜΜ/ΕΕΕΕ], από την τριμελή εξεταστική επιτροπή:`, { after: 360 }),
    ...META.committee.map((c) => p(c, { center: true, after: 80 })),
    p('', { after: 600 }),
    p('Ο Επιβλέπων                                                         Ο Διευθυντής του Τομέα', { center: true, after: 600 }),
    p('[Ονοματεπώνυμο]                                                    [Ονοματεπώνυμο]', { center: true }),
  ];
}

function declarationPage() {
  const p = (t, o = {}) => new Paragraph({ style: 'Body', spacing: { after: o.after ?? 160 }, children: runs(t) });
  return [
    new Paragraph({ children: [new PageBreak()] }),
    p(`© Copyright ${META.year} – ${META.author}, Πανεπιστήμιο Πατρών.`),
    p('Με την επιφύλαξη παντός δικαιώματος. Απαγορεύεται η αντιγραφή, αποθήκευση και διανομή της παρούσας εργασίας, εξ ολοκλήρου ή τμήματος αυτής, για εμπορικό σκοπό. Επιτρέπεται η ανατύπωση, αποθήκευση και διανομή για σκοπό μη κερδοσκοπικό, εκπαιδευτικής ή ερευνητικής φύσης, υπό την προϋπόθεση να αναφέρεται η πηγή προέλευσης και να διατηρείται το παρόν μήνυμα.', { after: 600 }),
    new Paragraph({ style: 'FrontTitle', children: [new TextRun('Υπεύθυνη Δήλωση')] }),
    p(`Ο κάτωθι υπογεγραμμένος ${META.author} του Τμήματος Μηχανικών Η/Υ και Πληροφορικής του Πανεπιστημίου Πατρών, γνωρίζοντας τις συνέπειες της λογοκλοπής, δηλώνω υπεύθυνα ότι η παρούσα εργασία με τίτλο «${META.titleEl}» αποτελεί προϊόν δικής μου εργασίας, και ότι όλες οι πηγές που χρησιμοποιήθηκαν αναφέρονται πλήρως και επακριβώς στο κείμενο και στη βιβλιογραφία.`),
    p('Δηλώνω επίσης ότι εργαλεία τεχνητής νοημοσύνης χρησιμοποιήθηκαν [περιγράψτε πώς, σύμφωνα με την πολιτική του Τμήματος].', { after: 600 }),
    p(`Ο Δηλών`, { after: 400 }),
    p(META.author),
  ];
}

function listPage(title, items) {
  return [
    new Paragraph({ style: 'FrontTitle', pageBreakBefore: true, children: [new TextRun(title)] }),
    ...items.map((t) => new Paragraph({ style: 'Body', alignment: AlignmentType.LEFT, spacing: { after: 80 }, children: runs(t) })),
  ];
}

// ---------- assemble ----------
// Ευχαριστίες go after the lists, so they are split off the abstracts
const [absText, ackText] = fs.readFileSync(path.join(EL, '00-perilipsi.md'), 'utf8').split(/^(?=# Ευχαριστίες)/m);
const abstracts = chapterBlocks('00-perilipsi.md', 0, true, absText);
const ack = ackText ? [new Paragraph({ children: [new PageBreak()] }), ...chapterBlocks('00-perilipsi.md', 0, true, ackText)] : [];

const chapterFiles = fs.readdirSync(EL).filter((f) => /^0[1-9].*\.md$/.test(f)).sort();
const body = [];
chapterFiles.forEach((f, i) => body.push(...chapterBlocks(f, i + 1, false)));

const refList = [
  new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, children: [new TextRun(`${chapterFiles.length + 1}  Βιβλιογραφία`)] }),
  ...citeOrder.map((k, i) => new Paragraph({
    style: 'Body', alignment: AlignmentType.LEFT,
    indent: { left: 640, hanging: 640 }, spacing: { after: 100 },
    tabStops: [{ type: TabStopType.LEFT, position: 640 }],
    children: [new TextRun(`[${i + 1}]\t`), ...runs(REFS[k])],
  })),
];
const unused = Object.keys(REFS).filter((k) => !citeOrder.includes(k));
if (unused.length) console.warn('References never cited:', unused.join(', '));

const footer = new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: HEAD, size: 20, color: GREY })] })] });

const doc = new Document({
  creator: META.author,
  title: META.titleEl,
  features: { updateFields: true },
  styles: {
    default: { document: { run: { font: BODY, size: 22 } } },
    paragraphStyles: [
      { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Body', quickFormat: true, run: { font: HEAD, size: 36, bold: true, color: BLUE }, paragraph: { spacing: { before: 0, after: 360 }, keepNext: true, outlineLevel: 0 } },
      { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Body', quickFormat: true, run: { font: HEAD, size: 28, bold: true, color: BLUE }, paragraph: { spacing: { before: 360, after: 160 }, keepNext: true, outlineLevel: 1 } },
      { id: 'Heading3', name: 'Heading 3', basedOn: 'Normal', next: 'Body', quickFormat: true, run: { font: HEAD, size: 24, bold: true, color: MID }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 2 } },
      { id: 'Body', name: 'Body Text Thesis', basedOn: 'Normal', quickFormat: true, run: { font: BODY, size: 22 }, paragraph: { alignment: AlignmentType.JUSTIFIED, spacing: { after: 140, line: 312 } } },
      { id: 'TableText', name: 'Table Text', basedOn: 'Normal', run: { font: BODY, size: 19 }, paragraph: { spacing: { before: 0, after: 0, line: 252 } } },
      { id: 'FrontTitle', name: 'Front Title', basedOn: 'Normal', next: 'Body', run: { font: HEAD, size: 36, bold: true, color: BLUE }, paragraph: { spacing: { before: 0, after: 360 }, keepNext: true } },
      { id: 'FigureCaption', name: 'Figure Caption', basedOn: 'Normal', run: { font: BODY, size: 19, italics: true, color: GREY }, paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 60, after: 280 } } },
      { id: 'TableCaption', name: 'Table Caption', basedOn: 'Normal', run: { font: BODY, size: 19, italics: true, color: GREY }, paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 240, after: 100 } } },
      { id: 'Formula', name: 'Formula', basedOn: 'Normal', run: { font: MATH, size: 23 }, paragraph: { alignment: AlignmentType.CENTER, spacing: { before: 120, after: 200 } } },
    ],
  },
  numbering: {
    config: [
      { reference: 'bullets', levels: [{ level: 0, format: LevelFormat.BULLET, text: '•', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 560, hanging: 280 } } } }] },
      { reference: 'numbers', levels: [{ level: 0, format: LevelFormat.DECIMAL, text: '%1.', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 560, hanging: 360 } } } }] },
    ],
  },
  sections: [
    { // title page: no number
      properties: { page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: MARGIN_TB, bottom: MARGIN_TB, left: MARGIN_LR, right: MARGIN_LR } } },
      children: [...titlePage(), ...committeePage(), ...declarationPage()],
    },
    { // front matter: roman numbers
      properties: { type: SectionType.NEXT_PAGE, page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: MARGIN_TB, bottom: MARGIN_TB, left: MARGIN_LR, right: MARGIN_LR }, pageNumbers: { start: 1, formatType: NumberFormat.LOWER_ROMAN } } },
      footers: { default: footer },
      children: [
        ...abstracts,
        new Paragraph({ style: 'FrontTitle', pageBreakBefore: true, children: [new TextRun('Πίνακας Περιεχομένων')] }),
        new TableOfContents('Πίνακας Περιεχομένων', { hyperlink: true, headingStyleRange: '1-3' }),
        new Paragraph({ style: 'FrontTitle', pageBreakBefore: true, children: [new TextRun('Ευρετήριο Εικόνων')] }),
        new TableOfContents('Ευρετήριο Εικόνων', { hyperlink: true, stylesWithLevels: [new d.StyleLevel('Figure Caption', 1)] }),
        new Paragraph({ style: 'FrontTitle', pageBreakBefore: true, children: [new TextRun('Ευρετήριο Πινάκων')] }),
        new TableOfContents('Ευρετήριο Πινάκων', { hyperlink: true, stylesWithLevels: [new d.StyleLevel('Table Caption', 1)] }),
        ...ack,
      ],
    },
    { // chapters: arabic numbers from 1
      properties: { type: SectionType.NEXT_PAGE, page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: MARGIN_TB, bottom: MARGIN_TB, left: MARGIN_LR, right: MARGIN_LR }, pageNumbers: { start: 1, formatType: NumberFormat.DECIMAL } } },
      footers: { default: footer },
      children: [...body, ...refList],
    },
  ],
});

Packer.toBuffer(doc).then(async (buf) => {
  // The caption indexes list one style each; written without a level, the field does not depend on
  // the locale's list separator ("," in English Word, ";" in Greek Word).
  const JSZip = require('jszip');
  const zip = await JSZip.loadAsync(buf);
  let xml = await zip.file('word/document.xml').async('string');
  xml = xml.replace(/\\t &quot;(Figure|Table) Caption,1&quot;/g, '\\t &quot;$1 Caption&quot;').replace(/\\t "(Figure|Table) Caption,1"/g, '\\t "$1 Caption"');
  zip.file('word/document.xml', xml);
  buf = await zip.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' });
  fs.writeFileSync(OUT, buf);
  console.log(`wrote ${OUT}: ${chapterFiles.length} chapters, ${figures.length} figures, ${tables.length} tables, ${citeOrder.length} references`);
});
