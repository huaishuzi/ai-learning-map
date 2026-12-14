import {getDocument} from "../../frontend/node_modules/pdfjs-dist/legacy/build/pdf.min.mjs";
import {fileURLToPath} from "node:url";
const resources=fileURLToPath(new URL("../../frontend/node_modules/pdfjs-dist/",import.meta.url));
const p = process.argv[2];
const doc = await getDocument({url:p, isEvalSupported:false, cMapPacked:true, cMapUrl:resources+'cmaps/', standardFontDataUrl:resources+'standard_fonts/'}).promise;
console.log("pages", doc.numPages);
const page = await doc.getPage(1);
const t = await page.getTextContent();
console.log("p1 text sample:", t.items.slice(0,12).map(i=>i.str).join(" | "));
