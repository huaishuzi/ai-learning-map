import {getDocument} from "./node_modules/pdfjs-dist/build/pdf.min.mjs";
const p = process.argv[2];
const doc = await getDocument({url:p, isEvalSupported:false}).promise;
console.log("pages", doc.numPages);
const page = await doc.getPage(1);
const t = await page.getTextContent();
console.log("p1 text sample:", t.items.slice(0,12).map(i=>i.str).join(" | "));
