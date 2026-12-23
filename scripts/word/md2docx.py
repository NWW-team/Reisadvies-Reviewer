"""Markdown naar Word in de NWW-stijl.

Gebruik: python3 scripts/word/md2docx.py invoer.md uitvoer.docx [titel]

Zet de Markdown met pandoc om en geeft het resultaat daarna de opmaak van
Nederland Wereldwijd: Segoe UI (staat op elke Windows-computer en komt qua vorm
het dichtst bij RijksSansTT), koppen in donkerblauw, een hemelblauwe lijn onder
de hoofdkoppen, tabellen met een donkerblauwe kopregel en citaten in een
lichtblauw vlak.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor, Cm

DONKERBLAUW = '154273'
HEMELBLAUW = '007BC7'
LICHTBLAUW = 'E5F1FA'
GRIJS = 'D0D0D0'
LETTER = 'Segoe UI'


def rgb(h):
    return RGBColor.from_string(h)


def zet_letter(stijl, grootte=None, kleur=None, vet=None):
    f = stijl.font
    f.name = LETTER
    rpr = stijl.element.get_or_add_rPr()
    fonts = rpr.find(qn('w:rFonts'))
    if fonts is None:
        fonts = OxmlElement('w:rFonts')
        rpr.insert(0, fonts)
    for attr in ('w:ascii', 'w:hAnsi', 'w:cs', 'w:eastAsia'):
        fonts.set(qn(attr), LETTER)
    for attr in ('w:asciiTheme', 'w:hAnsiTheme', 'w:cstheme', 'w:eastAsiaTheme'):
        if fonts.get(qn(attr)) is not None:
            del fonts.attrib[qn(attr)]
    if grootte:
        f.size = Pt(grootte)
    if kleur:
        f.color.rgb = rgb(kleur)
    if vet is not None:
        f.bold = vet


def rand(ppr, kant, kleur, dikte=8, ruimte=4):
    pbdr = ppr.find(qn('w:pBdr'))
    if pbdr is None:
        pbdr = OxmlElement('w:pBdr')
        # pBdr hoort na keepNext/keepLines/pageBreakBefore, voor shd/spacing.
        na = [qn(x) for x in ('w:pStyle', 'w:keepNext', 'w:keepLines', 'w:pageBreakBefore',
                              'w:framePr', 'w:widowControl', 'w:numPr', 'w:suppressLineNumbers')]
        plek = 0
        for i, kind in enumerate(list(ppr)):
            if kind.tag in na:
                plek = i + 1
        ppr.insert(plek, pbdr)
    el = OxmlElement(f'w:{kant}')
    el.set(qn('w:val'), 'single')
    el.set(qn('w:sz'), str(dikte))
    el.set(qn('w:space'), str(ruimte))
    el.set(qn('w:color'), kleur)
    pbdr.append(el)


def vlak(ppr, kleur):
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), kleur)
    # shd na pBdr
    pbdr = ppr.find(qn('w:pBdr'))
    if pbdr is not None:
        pbdr.addnext(shd)
    else:
        ppr.append(shd)


def celvlak(cel, kleur):
    tcpr = cel._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), kleur)
    tcpr.append(shd)


def tabelranden(tabel):
    tblpr = tabel._tbl.tblPr
    oud = tblpr.find(qn('w:tblBorders'))
    if oud is not None:
        tblpr.remove(oud)
    randen = OxmlElement('w:tblBorders')
    for kant in ('top', 'bottom', 'insideH'):
        el = OxmlElement(f'w:{kant}')
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), '4')
        el.set(qn('w:space'), '0')
        el.set(qn('w:color'), GRIJS)
        randen.append(el)
    # tblBorders hoort na tblW/jc/tblInd, voor tblLayout/tblCellMar/tblLook.
    voor = tblpr.find(qn('w:tblLayout'))
    if voor is None:
        voor = tblpr.find(qn('w:tblCellMar'))
    if voor is None:
        voor = tblpr.find(qn('w:tblLook'))
    if voor is not None:
        voor.addprevious(randen)
    else:
        tblpr.append(randen)


def herhaal_kopregel(rij):
    trpr = rij._tr.get_or_add_trPr()
    el = OxmlElement('w:tblHeader')
    trpr.append(el)


def main():
    invoer, uitvoer = Path(sys.argv[1]), Path(sys.argv[2])
    titel = sys.argv[3] if len(sys.argv) > 3 else None
    md = invoer.read_text(encoding='utf-8')
    # Links naar bestanden in de repo zeggen een lezer van het Word-document niets.
    md = re.sub(r'\[([^\]]+)\]\((?!https?:)[^)]+\)', r'\1', md)
    md = re.sub(r'`([^`]+)`', r'\1', md)
    with tempfile.TemporaryDirectory() as tmp:
        tussen = Path(tmp) / 'in.md'
        tussen.write_text(md, encoding='utf-8')
        args = ['pandoc', str(tussen), '-f', 'markdown', '-o', str(uitvoer),
                '--metadata', 'lang=nl-NL']
        if titel:
            args += ['--metadata', f'title={titel}']
        subprocess.run(args, check=True)

    doc = Document(str(uitvoer))
    # Pandoc noemt de stijlen "Heading 1"; python-docx zoekt via stijlen[naam] op een
    # andere spelling. Daarom een eigen opzoektabel op de naam zoals hij in het bestand staat.
    stijlen = {s.name: s for s in doc.styles if s.type == 1}
    for naam in ('Normal', 'Body Text', 'First Paragraph', 'Compact', 'Block Text'):
        if naam in stijlen:
            zet_letter(stijlen[naam], 10)
    koppen = {'Title': (20, DONKERBLAUW), 'Heading 1': (16, DONKERBLAUW),
              'Heading 2': (13, DONKERBLAUW), 'Heading 3': (11, HEMELBLAUW)}
    for naam, (grootte, kleur) in koppen.items():
        if naam in stijlen:
            zet_letter(stijlen[naam], grootte, kleur, True)
            stijlen[naam].font.italic = False
    for naam in ('Title', 'Heading 1'):
        if naam in stijlen:
            rand(stijlen[naam].element.get_or_add_pPr(), 'bottom', HEMELBLAUW, 12, 4)
    if 'Block Text' in stijlen:
        ppr = stijlen['Block Text'].element.get_or_add_pPr()
        rand(ppr, 'left', HEMELBLAUW, 24, 8)
        vlak(ppr, LICHTBLAUW)
    for s in doc.styles:
        if s.name == 'Hyperlink':
            s.font.color.rgb = rgb(HEMELBLAUW)

    for sectie in doc.sections:
        sectie.left_margin = sectie.right_margin = Cm(2.2)
        sectie.top_margin = sectie.bottom_margin = Cm(2)

    for tabel in doc.tables:
        tabel.alignment = WD_TABLE_ALIGNMENT.LEFT
        tabelranden(tabel)
        kop = tabel.rows[0]
        herhaal_kopregel(kop)
        for cel in kop.cells:
            celvlak(cel, DONKERBLAUW)
            for p in cel.paragraphs:
                for r in p.runs:
                    r.font.bold = True
                    r.font.color.rgb = rgb('FFFFFF')
        # Een lege invulrij krijgt hoogte, zodat er ruimte is om te schrijven.
        for rij in tabel.rows[1:]:
            if all(not c.text.strip() for c in rij.cells):
                rij.height = Cm(2.5)
    doc.save(str(uitvoer))


if __name__ == '__main__':
    main()
