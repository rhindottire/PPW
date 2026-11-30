"""
Authoritative generator script for Laporan Proyek Akhir Machine Learning.
Produces documents conforming strictly to:
1. Dosen Pengampu Guidelines ('FORMAT LAPORAN PROJECT AKHIR MACHINE LEARNING.pdf'):
   - Max 20 pages A4
   - Bagian Awal: Halaman Sampul, Abstrak (clean, no redundant identity table)
   - BAB I. INTRODUCTION (1.1 Latar Belakang, 1.2 Rumusan Masalah, 1.3 Tujuan Penelitian, 1.4 Manfaat & Penelitian Terkait)
   - BAB II. METHODS (2.1 Dataset, 2.2 Data Preprocessing, 2.3 Algoritma Machine Learning, 2.4 Skenario Eksperimen, 2.5 Evaluasi Model)
   - BAB III. RESULTS AND DISCUSSION (3.1 Hasil EDA, 3.2 Hasil Preprocessing, 3.3 Hasil Implementasi Model, 3.4 Hasil Evaluasi Model, 3.5 Pembahasan)
   - BAB IV. CONCLUSION (4.1 Kesimpulan, 4.2 Saran)
   - DAFTAR PUSTAKA (The user's exact 7 physical references [1]-[7] with live clickable DOI hyperlinks)
   - LAMPIRAN (1. Tautan Dataset, 2. Cuplikan Source Code, 3. Dokumentasi Hasil, 4. Dokumentasi Visualisasi)
   - Proper page break before every single chapter!
2. Beautiful Mathematical Equations (OMML in Word):
   - Native Office Math Markup Language (OMML) for Gini Impurity, Euclidean distance, Accuracy, Precision, Recall, and F1-Score.
3. Clickable Hyperlinks:
   - Native OpenXML hyperlinks (<w:hyperlink>) in Word and exported PDF for all URLs and DOIs.
4. FT UTM Academic Writing Governance:
   - Margins: 4-4-3-3 (Left 4.0 cm, Top 4.0 cm, Right 3.0 cm, Bottom 3.0 cm)
   - Font: Times New Roman, Text color Pure Black (#000000)
   - Line Spacing: 1.5, First-line indent 1.0 cm, Justified
   - Dynamic page numbers: Roman lower for section 1 (Abstrak), Arabic numerals starting at 1 for Section 2 (BAB I s/d LAMPIRAN)
"""

import os
from typing import Any, cast

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor


def set_cell_background(cell, hex_color):
    shading_elm = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading_elm)


def set_cell_margins(cell, top=50, bottom=50, left=100, right=100):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def add_hyperlink(paragraph, url, text, color="004B91", underline=True):
    """Add a clickable hyperlink to a paragraph in python-docx."""
    part = paragraph.part
    r_id = part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hyperlink = parse_xml(
        f'<w:hyperlink {nsdecls("w")} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="{r_id}"/>'
    )
    new_run = parse_xml(f"<w:r {nsdecls('w')}/>")
    rPr = parse_xml(f"<w:rPr {nsdecls('w')}/>")
    if color:
        rPr.append(parse_xml(f'<w:color {nsdecls("w")} w:val="{color}"/>'))
    if underline:
        rPr.append(parse_xml(f'<w:u {nsdecls("w")} w:val="single"/>'))
    rPr.append(
        parse_xml(
            f'<w:rFonts {nsdecls("w")} w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
        )
    )
    new_run.append(rPr)
    new_run_text = parse_xml(f"<w:t {nsdecls('w')}>{text}</w:t>")
    new_run.append(new_run_text)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)
    return hyperlink


def add_formula_gini(paragraph):
    xml = """
    <m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
      <m:oMath>
        <m:r><m:t>Gini(D) = 1 - </m:t></m:r>
        <m:nary>
          <m:naryPr>
            <m:chr m:val="∑"/>
            <m:limLoc m:val="undOvr"/>
          </m:naryPr>
          <m:sub><m:r><m:t>i=1</m:t></m:r></m:sub>
          <m:sup><m:r><m:t>C</m:t></m:r></m:sup>
          <m:e>
            <m:sSubSup>
              <m:e><m:r><m:t>p</m:t></m:r></m:e>
              <m:sub><m:r><m:t>i</m:t></m:r></m:sub>
              <m:sup><m:r><m:t>2</m:t></m:r></m:sup>
            </m:sSubSup>
          </m:e>
        </m:nary>
      </m:oMath>
    </m:oMathPara>
    """
    paragraph._p.append(parse_xml(xml))


def add_formula_euclidean(paragraph):
    xml = """
    <m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
      <m:oMath>
        <m:r><m:t>d(x, z) = </m:t></m:r>
        <m:rad>
          <m:radPr><m:degHide m:val="1"/></m:radPr>
          <m:deg/>
          <m:e>
            <m:nary>
              <m:naryPr>
                <m:chr m:val="∑"/>
                <m:limLoc m:val="undOvr"/>
              </m:naryPr>
              <m:sub><m:r><m:t>j=1</m:t></m:r></m:sub>
              <m:sup><m:r><m:t>d</m:t></m:r></m:sup>
              <m:e>
                <m:sSup>
                  <m:e>
                    <m:d>
                      <m:dPr><m:begChr m:val="("/><m:endChr m:val=")"/></m:dPr>
                      <m:e>
                        <m:sSub><m:e><m:r><m:t>x</m:t></m:r></m:e><m:sub><m:r><m:t>j</m:t></m:r></m:sub></m:sSub>
                        <m:r><m:t> - </m:t></m:r>
                        <m:sSub><m:e><m:r><m:t>z</m:t></m:r></m:e><m:sub><m:r><m:t>j</m:t></m:r></m:sub></m:sSub>
                      </m:e>
                    </m:d>
                  </m:e>
                  <m:sup><m:r><m:t>2</m:t></m:r></m:sup>
                </m:sSup>
              </m:e>
            </m:nary>
          </m:e>
        </m:rad>
      </m:oMath>
    </m:oMathPara>
    """
    paragraph._p.append(parse_xml(xml))


def add_formula_accuracy(paragraph):
    xml = """
    <m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
      <m:oMath>
        <m:r><m:t>Accuracy = </m:t></m:r>
        <m:f>
          <m:num><m:r><m:t>TP + TN</m:t></m:r></m:num>
          <m:den><m:r><m:t>TP + TN + FP + FN</m:t></m:r></m:den>
        </m:f>
      </m:oMath>
    </m:oMathPara>
    """
    paragraph._p.append(parse_xml(xml))


def add_formula_precision(paragraph):
    xml = """
    <m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
      <m:oMath>
        <m:r><m:t>Precision = </m:t></m:r>
        <m:f>
          <m:num><m:r><m:t>TP</m:t></m:r></m:num>
          <m:den><m:r><m:t>TP + FP</m:t></m:r></m:den>
        </m:f>
      </m:oMath>
    </m:oMathPara>
    """
    paragraph._p.append(parse_xml(xml))


def add_formula_recall(paragraph):
    xml = """
    <m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
      <m:oMath>
        <m:r><m:t>Recall = </m:t></m:r>
        <m:f>
          <m:num><m:r><m:t>TP</m:t></m:r></m:num>
          <m:den><m:r><m:t>TP + FN</m:t></m:r></m:den>
        </m:f>
      </m:oMath>
    </m:oMathPara>
    """
    paragraph._p.append(parse_xml(xml))


def add_formula_f1(paragraph):
    xml = """
    <m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">
      <m:oMath>
        <m:sSub><m:e><m:r><m:t>F</m:t></m:r></m:e><m:sub><m:r><m:t>1</m:t></m:r></m:sub></m:sSub>
        <m:r><m:t> = 2 × </m:t></m:r>
        <m:f>
          <m:num><m:r><m:t>Precision × Recall</m:t></m:r></m:num>
          <m:den><m:r><m:t>Precision + Recall</m:t></m:r></m:den>
        </m:f>
      </m:oMath>
    </m:oMathPara>
    """
    paragraph._p.append(parse_xml(xml))


def build_complete_report():
    doc = docx.Document()

    # Base Normal Style setup
    style_normal = cast(Any, doc.styles["Normal"])
    font = style_normal.font
    font.name = "Times New Roman"
    font.size = Pt(12)
    font.color.rgb = RGBColor(0, 0, 0)

    # Helper function for adding paragraphs
    def add_p(
        text="",
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_before=0,
        space_after=3,
        line_spacing=1.5,
        bold=False,
        italic=False,
        indent=0.3937,
    ):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = line_spacing
        if indent and align == WD_ALIGN_PARAGRAPH.JUSTIFY:
            p.paragraph_format.first_line_indent = Inches(indent)
        if text:
            r = p.add_run(text)
            r.font.name = "Times New Roman"
            r.font.size = Pt(12)
            r.font.bold = bold
            r.font.italic = italic
            r.font.color.rgb = RGBColor(0, 0, 0)
        return p

    def add_heading_bab(bab_num, bab_title=None):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.line_spacing = 1.15
        if bab_title:
            text = f"{bab_num}\n{bab_title}"
        else:
            text = bab_num
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(14)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0, 0, 0)
        return p

    def add_heading_sub(title):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(title)
        r.font.name = "Times New Roman"
        r.font.size = Pt(12)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0, 0, 0)
        return p

    def add_caption_table(title):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(5)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(title)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0, 0, 0)
        return p

    def add_caption_figure(title):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(5)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(title)
        r.font.name = "Times New Roman"
        r.font.size = Pt(9.5)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0, 0, 0)
        return p

    def add_code_snippet(code_text):
        tbl = doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = tbl.cell(0, 0)
        cell.width = Inches(5.5)
        set_cell_background(cell, "F4F6F8")
        set_cell_margins(cell, top=60, bottom=60, left=120, right=120)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(code_text)
        r.font.name = "Consolas"
        r.font.size = Pt(8.5)
        r.font.color.rgb = RGBColor(33, 33, 33)

    # ==================== SECTION 1: COVER (NO PAGE NUMBER) ====================
    s1 = doc.sections[0]
    s1.page_width = Inches(21.0 / 2.54)
    s1.page_height = Inches(29.7 / 2.54)
    s1.top_margin = Inches(4.0 / 2.54)
    s1.bottom_margin = Inches(3.0 / 2.54)
    s1.left_margin = Inches(4.0 / 2.54)
    s1.right_margin = Inches(3.0 / 2.54)

    # --- COVER PAGE ---
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(4)
    p_title.paragraph_format.line_spacing = 1.15
    r1 = p_title.add_run("LAPORAN PROYEK AKHIR MACHINE LEARNING\n")
    r1.font.name = "Times New Roman"
    r1.font.size = Pt(14)
    r1.font.bold = True
    r2 = p_title.add_run(
        "PREDIKSI KEBERHASILAN AKADEMIK DAN DETEKSI DINI RISIKO PUTUS STUDI (STUDENT DROPOUT) MENGGUNAKAN ALGORITMA DECISION TREE DAN K-NEAREST NEIGHBORS (KNN)\n"
    )
    r2.font.name = "Times New Roman"
    r2.font.size = Pt(13)
    r2.font.bold = True

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_before = Pt(2)
    p_sub.paragraph_format.space_after = Pt(10)
    r_sub = p_sub.add_run(
        "Laporan Proyek Akhir Praktikum / Ujian Akhir Semester (UAS)\nMata Kuliah Machine Learning (Kelas A)"
    )
    r_sub.font.name = "Times New Roman"
    r_sub.font.size = Pt(11)
    r_sub.font.italic = True

    # Logo UTM
    logo_path = "resource/ML/report/figures/logo_utm.jpg"
    if os.path.exists(logo_path):
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.paragraph_format.space_before = Pt(2)
        p_logo.paragraph_format.space_after = Pt(12)
        p_logo.add_run().add_picture(logo_path, width=Inches(1.8))

    # Identitas Tim & Dosen
    p_ident = doc.add_paragraph()
    p_ident.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ident.paragraph_format.space_before = Pt(2)
    p_ident.paragraph_format.space_after = Pt(12)
    p_ident.paragraph_format.line_spacing = 1.15

    r_d = p_ident.add_run("Dosen Pengampu:\nAch. Khozaimi, S.Kom., M.Kom.\n\n")
    r_d.font.name = "Times New Roman"
    r_d.font.size = Pt(11)
    r_d.font.bold = True

    r_tm = p_ident.add_run("Disusun Oleh (Kelompok):\n")
    r_tm.font.name = "Times New Roman"
    r_tm.font.size = Pt(11)
    r_tm.font.bold = True

    r_m1 = p_ident.add_run("1. Achmad Ridho Fa'iz (NIM: 230411100197) — Ketua\n")
    r_m1.font.name = "Times New Roman"
    r_m1.font.size = Pt(10.5)
    r_m2 = p_ident.add_run("2. Moch Lintang Akbar P (NIM: 230411100051) — Anggota\n")
    r_m2.font.name = "Times New Roman"
    r_m2.font.size = Pt(10.5)

    p_inst = doc.add_paragraph()
    p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_inst.paragraph_format.space_before = Pt(6)
    p_inst.paragraph_format.space_after = Pt(0)
    p_inst.paragraph_format.line_spacing = 1.15
    r_inst = p_inst.add_run(
        "PROGRAM STUDI S1 TEKNIK INFORMATIKA\nFAKULTAS TEKNIK\nUNIVERSITAS TRUNOJOYO MADURA\n2026"
    )
    r_inst.font.name = "Times New Roman"
    r_inst.font.size = Pt(12)
    r_inst.font.bold = True

    # ==================== SECTION 2: ABSTRAK (STARTS AT 'i') ====================
    s2 = doc.add_section()
    s2.page_width = Inches(21.0 / 2.54)
    s2.page_height = Inches(29.7 / 2.54)
    s2.top_margin = Inches(4.0 / 2.54)
    s2.bottom_margin = Inches(3.0 / 2.54)
    s2.left_margin = Inches(4.0 / 2.54)
    s2.right_margin = Inches(3.0 / 2.54)
    s2.header.is_linked_to_previous = False
    s2.footer.is_linked_to_previous = False

    pgNumType2 = parse_xml(
        r'<w:pgNumType {} w:fmt="romanLower" w:start="1"/>'.format(nsdecls("w"))
    )
    s2._sectPr.append(pgNumType2)

    f2 = s2.footer
    p_f2 = f2.paragraphs[0]
    p_f2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_f2 = p_f2.add_run()
    r_f2.font.name = "Times New Roman"
    r_f2.font.size = Pt(11)
    r_f2._r.append(
        parse_xml(r'<w:fldChar {} w:fldCharType="begin"/>'.format(nsdecls("w")))
    )
    r_f2._r.append(
        parse_xml(
            r'<w:instrText {} xml:space="preserve"> PAGE \* roman </w:instrText>'.format(
                nsdecls("w")
            )
        )
    )
    r_f2._r.append(
        parse_xml(r'<w:fldChar {} w:fldCharType="separate"/>'.format(nsdecls("w")))
    )
    r_f2._r.append(
        parse_xml(r'<w:fldChar {} w:fldCharType="end"/>'.format(nsdecls("w")))
    )

    # --- ABSTRAK (CLEAN, FITS PERFECTLY ON PAGE 2) ---
    add_heading_bab("ABSTRAK")
    add_p(
        "Tingginya angka putus studi (student dropout) di perguruan tinggi merupakan ancaman sistemik yang merugikan mahasiswa secara moral dan sosio-ekonomi, serta mendegradasi mutu akreditasi dan stabilitas operasional universitas. Pola mitigasi konvensional yang reaktif sering kali terlambat karena tindakan intervensi baru diberikan setelah mahasiswa menunggak SPP berulang kali atau mengumpulkan kegagalan evaluasi SKS semester lanjutan. Penelitian proyek akhir ini memanfaatkan metodologi Machine Learning terawasi (Supervised Binary Classification) untuk membangun sistem peringatan dini (Early Warning System) keberhasilan studi mahasiswa berbasis dataset benchmark UCI Machine Learning Repository (4.424 data mahasiswa). Eksperimen membandingkan kinerja model Decision Tree (CART) yang mengedepankan interpretabilitas aturan hierarkis white-box dan algoritma instance-based K-Nearest Neighbors (KNN). Metodologi dibangun berbasis siklus CRISP-DM dengan isolasi 794 sampel aktif Enrolled ke kolam simulasi intervensi, rekayasa 4 fitur rasio efisiensi kelulusan SKS, partisi 3-arah berstrata (70% Latih : 15% Validasi : 15% Uji), serta arsitektur Dual Preprocessing Pipeline (skala asli untuk Decision Tree dan StandardScaler untuk KNN) guna menjamin kebebasan dari kebocoran data (anti-data leakage).",
        space_after=6,
        line_spacing=1.2,
    )
    add_p(
        "Hasil pengujian independen pada 545 data uji murni membuktikan keunggulan mutlak Decision Tree (max_depth=5) atas KNN (K=11). Decision Tree mencatatkan Akurasi 91,56%, ROC-AUC 0,9458, dan terutama pada metrik paling kritis yaitu Recall Dropout sebesar 87,32% dengan F1-Score 89,00%, di mana model hanya meluputkan 27 kasus putus studi (berbanding 54 kasus luput pada KNN dengan Recall 74,65%). Analisis Feature Importance membuktikan bahwa rasio kelulusan SKS tahun pertama (bobot 83,27%) dan status kepatuhan pembayaran SPP (bobot 4,93%) merupakan faktor determinan utama. Simulasi deteksi dini pada 794 data mahasiswa aktif (Enrolled) berhasil mengidentifikasi 362 mahasiswa (45,59%) pada zona merah risiko tinggi yang memerlukan tindakan mitigasi proaktif. Temuan ini merekomendasikan SOP intervensi cepat tanggap finansial dan akademik bagi pengelola program studi.",
        space_after=8,
        line_spacing=1.2,
    )

    p_kw = doc.add_paragraph()
    p_kw.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_kw.paragraph_format.space_before = Pt(4)
    p_kw.paragraph_format.space_after = Pt(0)
    r_kwt = p_kw.add_run("Kata Kunci: ")
    r_kwt.font.name = "Times New Roman"
    r_kwt.font.size = Pt(11)
    r_kwt.font.bold = True
    r_kwi = p_kw.add_run(
        "Student Dropout, Educational Data Mining, Decision Tree, K-Nearest Neighbors, Early Warning System, Dual Preprocessing Pipeline, CRISP-DM."
    )
    r_kwi.font.name = "Times New Roman"
    r_kwi.font.size = Pt(11)
    r_kwi.font.italic = True

    # ==================== SECTION 3: BAB I TO LAMPIRAN ====================
    s3 = doc.add_section()
    s3.page_width = Inches(21.0 / 2.54)
    s3.page_height = Inches(29.7 / 2.54)
    s3.top_margin = Inches(4.0 / 2.54)
    s3.bottom_margin = Inches(3.0 / 2.54)
    s3.left_margin = Inches(4.0 / 2.54)
    s3.right_margin = Inches(3.0 / 2.54)
    s3.different_first_page_header_footer = False
    s3.header.is_linked_to_previous = False
    s3.footer.is_linked_to_previous = False

    pgNumType3 = parse_xml(
        r'<w:pgNumType {} w:fmt="decimal" w:start="1"/>'.format(nsdecls("w"))
    )
    s3._sectPr.append(pgNumType3)

    f3 = s3.footer
    p_f3 = f3.paragraphs[0]
    p_f3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_f3 = p_f3.add_run()
    r_f3.font.name = "Times New Roman"
    r_f3.font.size = Pt(11)
    r_f3._r.append(
        parse_xml(r'<w:fldChar {} w:fldCharType="begin"/>'.format(nsdecls("w")))
    )
    r_f3._r.append(
        parse_xml(
            r'<w:instrText {} xml:space="preserve"> PAGE \* ARABIC </w:instrText>'.format(
                nsdecls("w")
            )
        )
    )
    r_f3._r.append(
        parse_xml(r'<w:fldChar {} w:fldCharType="separate"/>'.format(nsdecls("w")))
    )
    r_f3._r.append(
        parse_xml(r'<w:fldChar {} w:fldCharType="end"/>'.format(nsdecls("w")))
    )

    # --- BAB I. INTRODUCTION ---
    add_heading_bab("BAB I", "INTRODUCTION")
    add_heading_sub("1.1 Latar Belakang")
    add_p(
        "Tingginya angka putus studi (student dropout) merupakan salah satu ancaman sistemik paling kritis yang dihadapi oleh perguruan tinggi di seluruh dunia. Fenomena atrisi mahasiswa ini tidak hanya merugikan individu mahasiswa dari segi masa depan karier dan psikososial, tetapi juga mendegradasi reputasi akademik institusi, menurunkan angka efisiensi edukasi, serta menimbulkan kerugian finansial institusional yang substansial akibat hilangnya potensi perolehan Sumbangan Pembinaan Pendidikan (SPP) berkelanjutan. Dalam tata kelola universitas modern, pencegahan putus studi menuntut transformasi dari pendekatan birokrasi reaktif menjadi sistem deteksi dini yang proaktif dan preventif [1]."
    )
    add_p(
        "Kajian literatur Educational Data Mining (EDM) menunjukkan bahwa peristiwa putus studi jarang terjadi secara spontan atau tiba-tiba. Sebaliknya, atrisi merupakan proses penurunan keterlibatan (disengagement) bertahap yang jejak gejalanya telah terekam secara jelas sejak semester-semester awal perkuliahan, seperti akumulasi beban SKS yang tidak lulus, anjloknya indeks prestasi, penunggakan cicilan uang kuliah, hingga kerentanan sosio-demografis [2]. Sayangnya, data historis yang melimpah pada sistem informasi akademik kampus acap kali hanya berakhir sebagai arsip administratif pasif tanpa diolah menjadi wawasan prediktif yang bernilai strategis."
    )
    add_p(
        "Oleh karena itu, proyek akhir ini memanfaatkan kekuatan metodologi Machine Learning terawasi (Supervised Learning) untuk membangun sistem peringatan dini (Early Warning System) keberhasilan studi mahasiswa. Menggunakan dataset rujukan internasional dari UCI Machine Learning Repository berjudul 'Predict Students' Dropout and Academic Success' (Martins et al., 2021) [1], penelitian ini membandingkan dua paradigma pembelajaran yang saling melengkapi: algoritma pohon keputusan Decision Tree (CART) yang mengedepankan interpretabilitas aturan hierarkis berbasis logika IF-THEN [3], dan algoritma berbasis memori tetangga terdekat K-Nearest Neighbors (KNN) yang menangkap batas keputusan non-linear berbasis kemiripan profil holistik mahasiswa [4]."
    )

    add_heading_sub("1.2 Rumusan Masalah")
    add_p(
        "Berdasarkan latar belakang krisis atrisi di atas, rumusan masalah dalam proyek akhir ini ditetapkan sebagai berikut:"
    )
    add_p(
        "1. Identifikasi Faktor Risiko Determinan: Variabel kurikuler, finansial, dan demografis manakah yang memiliki bobot kepentingan tertinggi (feature importance) dalam memicu kegagalan studi mahasiswa?"
    )
    add_p(
        "2. Evaluasi Kinerja Komparatif Model: Bagaimana perbandingan performa empiris antara Decision Tree dan K-Nearest Neighbors pada data uji murni bebas kebocoran (test set 15%), khususnya pada metrik sensitivitas Recall dan F1-Score pada kelas berisiko tinggi (Dropout)?"
    )
    add_p(
        "3. Efektivitas Simulasi Sistem Deteksi Dini: Seberapa efektif model klasifikasi terbaik dalam memetakan tingkat risiko (triage) pada 794 data mahasiswa aktif (Enrolled) guna memicu Standard Operating Procedure (SOP) intervensi manajerial kampus?"
    )

    add_heading_sub("1.3 Tujuan Penelitian")
    add_p(
        "Tujuan yang dicapai melalui pengerjaan proyek akhir Machine Learning ini mencakup:"
    )
    add_p(
        "1. Membangun Pipeline Klasifikasi Biner Terstandarisasi: Mengembangkan alur komputasi mandiri dari penyaringan 3.630 data biner definitif, rekayasa 4 fitur rasio akademik, partisi 3-arah berstrata (70:15:15), hingga arsitektur Dual Preprocessing Pipeline [5]."
    )
    add_p(
        "2. Menemukan Hyperparameter Optimal Bebas Data Leakage: Melakukan penalaan sistematis parameter kedalaman max_depth pada Decision Tree dan jumlah tetangga K pada KNN murni pada data validasi."
    )
    add_p(
        "3. Membuktikan Kemenangan Model & Merumuskan SOP Manajerial: Mengevaluasi kedua model pada data uji independen untuk membuktikan keunggulan Decision Tree dalam menekan angka False Negative, serta mensimulasikan sistem deteksi dini bagi 794 mahasiswa aktif."
    )

    add_heading_sub("1.4 Manfaat Penelitian & Penelitian Terkait")
    add_p(
        "Manfaat yang dihasilkan dari proyek akhir ini terbagi ke dalam dimensi praktis dan akademis: 1) Bagi Pimpinan Universitas & BAAK, menyediakan landasan analitik berbasis bukti untuk mengalokasikan anggaran beasiswa darurat dan restrukturisasi cicilan SPP secara proaktif; 2) Bagi Dosen Wali (Pembimbing Akademik), memperoleh instrumen deteksi dini transparan (White-Box rules) untuk memetakan mahasiswa bimbingan yang membutuhkan konseling intensif; 3) Bagi Mahasiswa, memperoleh kesempatan intervensi akademik dan finansial sedini mungkin sebelum terlanjur dijatuhi sanksi pemutusan hak studi permanen."
    )
    add_p(
        "Tinjauan Penelitian Terkait: Educational Data Mining (EDM) berkembang pesat dalam menganalisis data riil kampus guna memahami karakteristik atrisi mahasiswa [2]. Penelitian rujukan utama oleh Martins et al. (2021) [1] pada Instituto Politécnico de Portalegre membuktikan bahwa integrasi rekam jejak akademik tahun pertama dan kondisi finansial menghasilkan daya prediksi kelulusan yang tinggi. Algoritma Decision Tree CART (Breiman et al., 1984) [3] dan K-Nearest Neighbors (Cover & Hart, 1967) [4] banyak dijadikan acuan benchmark komparasi klasifikasi data tabular. Metodologi CRISP-DM (Wirth & Hipp, 2000) [5] menjadi fondasi baku rekayasa proses penambangan data. Dalam penanganan ketidakseimbangan kelas biner, He dan Garcia (2009) [6] menggarisbawahi bahaya The Accuracy Trap yang menuntut pembobotan kelas biaya (cost-sensitive learning) atau metrik Recall terfokus. Seluruh implementasi komputasi saintifik dalam penelitian ini dieksekusi menggunakan pustaka Scikit-Learn (Pedregosa et al., 2011) [7]."
    )

    # PAGE BREAK TO BAB II
    doc.add_page_break()

    # --- BAB II. METHODS ---
    add_heading_bab("BAB II", "METHODS")
    add_heading_sub("2.1 Dataset")

    p_ds = add_p(
        "Dataset penelitian bersumber dari UCI Machine Learning Repository yang dipublikasikan oleh Valentim Realinho, Mónica V. Martins, Jorge Machado, dan Luís Baptista dari Instituto Politécnico de Portalegre, Portugal [1]. Berkas data daring dapat diakses langsung pada "
    )
    add_hyperlink(
        p_ds,
        "https://archive.ics.uci.edu/dataset/697/predict+students+dropout+and+academic+success",
        "Repositori Resmi UCI Machine Learning",
    )
    r_ds_end = p_ds.add_run(
        ". Dataset mencakup 4.424 baris data mahasiswa dengan 36 atribut prediktor awal yang terbagi ke dalam 3 dimensi informasi: demografis (usia, jenis kelamin, status pernikahan), sosial-ekonomi (kualifikasi dan pekerjaan orang tua, kondisi ekonomi makro), dan performa kurikuler akademik (SKS terdaftar, SKS dievaluasi, SKS disetujui, dan nilai pada semester 1 dan semester 2)."
    )
    r_ds_end.font.name = "Times New Roman"
    r_ds_end.font.size = Pt(12)

    add_caption_table(
        "Tabel 2.1 Distribusi Komposisi Status Mahasiswa pada Dataset Mentah UCI"
    )
    t_raw = doc.add_table(rows=4, cols=4)
    t_raw.alignment = WD_TABLE_ALIGNMENT.CENTER
    h_raw = [
        "Status Target Asli",
        "Jumlah Baris",
        "Proporsi (%)",
        "Peran dalam Penelitian",
    ]
    for i, h in enumerate(h_raw):
        c = t_raw.cell(0, i)
        set_cell_background(c, "E0E0E0")
        set_cell_margins(c, top=50, bottom=50, left=100, right=100)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(9.5)
        r.font.bold = True

    d_raw = [
        (
            "Graduate (Lulus)",
            "2.209",
            "49,93%",
            "Kelas Mayoritas Target Definitif (Label 0)",
        ),
        (
            "Dropout (Putus Studi)",
            "1.421",
            "32,12%",
            "Kelas Minoritas Target Berisiko (Label 1)",
        ),
        (
            "Enrolled (Aktif Kuliah)",
            "794",
            "17,95%",
            "Diisolasi: Kolam Simulasi Peringatan Dini",
        ),
    ]
    for row_idx, d in enumerate(d_raw, start=1):
        for col_idx, val in enumerate(d):
            c = t_raw.cell(row_idx, col_idx)
            set_cell_margins(c, top=50, bottom=50, left=100, right=100)
            p = c.paragraphs[0]
            p.alignment = (
                WD_ALIGN_PARAGRAPH.CENTER
                if col_idx in [0, 1, 2]
                else WD_ALIGN_PARAGRAPH.LEFT
            )
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(9)

    add_p(
        "Isolasi Sampel Transisi Enrolled & Formulasi Target Biner Definitif: Dalam dataset mentah, terdapat 794 baris data berstatus 'Enrolled' (17,95%). Berdasarkan dokumentasi institusional dan publikasi rujukan Martins et al. (2021) [1], status kelulusan diekstraksi pada akhir durasi normal kurikulum sarjana (3 tahun / 6 semester). Mahasiswa 'Enrolled' adalah mahasiswa yang masih aktif menyelesaikan sisa SKS atau perbaikan nilai. Status ini merupakan proses yang sedang berjalan (censored ongoing process), bukan takdir akhir (terminal outcome). Memasukkan sampel Enrolled ke dalam data pelatihan terbukti menimbulkan ambiguitas label (label noise) yang menjatuhkan akurasi model menjadi ~77% [1]."
    )
    add_p(
        "Oleh karena itu, penelitian ini mengisolasi seluruh 794 sampel Enrolled ke dalam berkas terpisah yang dialokasikan khusus sebagai kolam simulasi sistem deteksi dini. Proses pelatihan dan pengujian murni difokuskan pada 3.630 baris data berstatus pasti: Lulus (Graduate = 0) vs Putus Studi (Dropout = 1). Formulasi biner definitif ini membersihkan batas kelas dan menaikkan potensi akurasi diskriminasi model ke kisaran 88% hingga 92%."
    )

    add_heading_sub("2.2 Data Preprocessing")
    add_p(
        "Tahapan prapemrosesan data mencakup audit kualitas data, rekayasa fitur, partisi bebas kebocoran, dan arsitektur pipeline:"
    )
    add_p(
        "1. Audit Integritas Data: Pemeriksaan menyeluruh membuktikan integritas dataset UCI dengan 0 baris kosong (missing values) dan 0 baris duplikasi."
    )
    add_p(
        "2. Rekayasa Fitur Rasio Akademik: Eksplorasi data awal mengungkap adanya multikolinearitas linear sangat tinggi antara performa semester 1 dan semester 2 (korelasi Pearson r mencapai 0,90 hingga 0,94). Redundansi dimensi ini tidak efisien bagi algoritma machine learning. Untuk mengatasi permasalahan tersebut, dilakukan rekayasa fitur (feature engineering) dengan membentuk 4 fitur rasio akademik baru: curricular_sem1_success_ratio (approved / enrolled), curricular_sem2_success_ratio (approved / enrolled), curricular_eval_efficiency (approved / evaluations), dan curricular_grade_delta (grade sem 2 - grade sem 1)."
    )
    add_p(
        "3. Desain Partisi 3-Arah Berstrata 70:15:15 Bebas Kebocoran Data: Untuk menjamin integritas ilmiah dan mencegah kebocoran data (data leakage), dataset biner 3.630 baris dipartisi menggunakan metode Stratified 3-Way Splitting menjadi tiga himpunan independen:"
    )

    add_caption_table(
        "Tabel 2.2 Alokasi Partisi Dataset 3-Arah Berstrata dan Kolam Simulasi"
    )
    t_part = doc.add_table(rows=5, cols=5)
    t_part.alignment = WD_TABLE_ALIGNMENT.CENTER
    h_part = [
        "Himpunan Bagian",
        "Jumlah Sampel",
        "Dropout (1)",
        "Graduate (0)",
        "Tujuan Eksperimen",
    ]
    for i, h in enumerate(h_part):
        c = t_part.cell(0, i)
        set_cell_background(c, "E0E0E0")
        set_cell_margins(c, top=50, bottom=50, left=100, right=100)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(9.5)
        r.font.bold = True

    d_part = [
        (
            "Training Set (70%)",
            "2.541",
            "995 (39,16%)",
            "1.546 (60,84%)",
            "Pelatihan Bobot Model Internal",
        ),
        (
            "Validation Set (15%)",
            "544",
            "213 (39,15%)",
            "331 (60,85%)",
            "Penalaan Hyperparameter (Tuning)",
        ),
        (
            "Test Set Murni (15%)",
            "545",
            "213 (39,08%)",
            "332 (60,92%)",
            "Evaluasi Akhir Independen",
        ),
        (
            "Simulation Pool (Enrolled)",
            "794",
            "—",
            "—",
            "Simulasi Peringatan Dini Kampus",
        ),
    ]
    for row_idx, d in enumerate(d_part, start=1):
        for col_idx, val in enumerate(d):
            c = t_part.cell(row_idx, col_idx)
            set_cell_margins(c, top=50, bottom=50, left=100, right=100)
            p = c.paragraphs[0]
            p.alignment = (
                WD_ALIGN_PARAGRAPH.CENTER
                if col_idx in [0, 1, 2, 3]
                else WD_ALIGN_PARAGRAPH.LEFT
            )
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(9)

    add_p(
        "4. Arsitektur Dual Preprocessing Pipeline: Membandingkan Decision Tree dan KNN menggunakan satu bentuk data mentah yang sama adalah sebuah kecacatan eksperimen karena kedua algoritma memiliki asumsi matematis yang bertolak belakang. Oleh karena itu, dirancang arsitektur Dual Preprocessing Pipeline: Pipeline Decision Tree (Skala Asli) bekerja berdasarkan perangkingan nilai sehingga data dibiarkan dalam skala asli (unscaled) agar aturan pohon konkret, dipadukan dengan pembobotan kelas seimbang (class_weight='balanced'); Pipeline KNN (StandardScaler) wajib menggunakan normalisasi StandardScaler (mean = 0, std = 1) yang di-fit murni pada data latih agar fitur bernilai besar tidak mendominasi perhitungan jarak Euclidean."
    )

    add_heading_sub("2.3 Algoritma Machine Learning")
    add_p(
        "Pendekatan yang digunakan dalam proyek akhir ini adalah Supervised Learning (Pembelajaran Terawasi) untuk tugas Klasifikasi Biner (Binary Classification). Pemilihan klasifikasi biner dan penolakan terhadap pendekatan regresi didasari oleh tiga alasan: 1) Sifat alami variabel target diskrit nominal ('Graduate' vs 'Dropout'); 2) Kebutuhan intervensi manajerial kampus yang memerlukan batas keputusan (decision boundary) tegas untuk memicu SOP konseling; 3) Pelanggaran asumsi matematis regresi linear pada target biner (menghasilkan probabilitas tidak valid < 0 atau > 1)."
    )
    add_p(
        "1. Decision Tree (CART - Breiman et al., 1984) [3]: Algoritma eager learning non-parametrik yang mempartisi ruang fitur secara rekursif menjadi subset homogen menggunakan penurunan ketidakmurnian Gini (Gini Impurity):"
    )

    # Beautiful OMML Equation for Gini Impurity
    p_eq_gini = doc.add_paragraph()
    p_eq_gini.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eq_gini.paragraph_format.space_before = Pt(2)
    p_eq_gini.paragraph_format.space_after = Pt(4)
    add_formula_gini(p_eq_gini)

    add_p(
        "Keunggulan utama Decision Tree terletak pada sifat interpretabilitas 'White Box', menghasilkan aturan IF-THEN konkret yang dapat diaudit dosen wali tanpa memerlukan latar belakang matematika lanjut."
    )
    add_p(
        "2. K-Nearest Neighbors (KNN - Cover & Hart, 1967) [4]: Algoritma instance-based learning (lazy learner) yang mengukur kedekatan geometris terhadap sampel data latih menggunakan jarak Euclidean:"
    )

    # Beautiful OMML Equation for Euclidean Distance
    p_eq_euc = doc.add_paragraph()
    p_eq_euc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eq_euc.paragraph_format.space_before = Pt(2)
    p_eq_euc.paragraph_format.space_after = Pt(4)
    add_formula_euclidean(p_eq_euc)

    add_p(
        "Kelas prediksi ditentukan melalui voting berbobot jarak (distance-weighted). KNN sangat baik dalam menangkap batas kelas non-linear tetapi rentan terhadap perbedaan skala fitur (curse of dimensionality)."
    )

    add_heading_sub("2.4 Skenario Eksperimen")
    add_p(
        "Skenario penelitian dirancang mengikuti siklus metodologi CRISP-DM (Wirth & Hipp, 2000) [5] secara modular: 1) Business & Data Understanding: isolasi 794 sampel Enrolled dan audit data; 2) Data Preparation: rekayasa 4 fitur rasio SKS dan partisi 3-arah berstrata (70:15:15); 3) Modeling & Dual Pipeline: pelatihan Decision Tree pada data asli dan KNN pada data terstandarisasi; 4) Hyperparameter Tuning: pencarian max_depth dan K optimal murni pada data validasi; 5) Evaluation: pengujian independen pada 545 data uji murni; 6) Deployment Simulation: inferensi pada 794 mahasiswa aktif untuk memetakan tingkat risiko manajerial kampus."
    )

    fc_path = "resource/ML/report/figures/flowchart_skenario.png"
    if os.path.exists(fc_path):
        p_fc = doc.add_paragraph()
        p_fc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_fc.paragraph_format.space_before = Pt(2)
        p_fc.paragraph_format.space_after = Pt(2)
        p_fc.add_run().add_picture(fc_path, width=Inches(4.2))
        add_caption_figure(
            "Gambar 2.1 Diagram Alir Skenario Eksperimen CRISP-DM dan Dual Preprocessing Pipeline"
        )

    add_heading_sub("2.5 Evaluasi Model")
    add_p(
        "Pada populasi 3.630 data biner definitif, terdapat ketidakseimbangan kelas moderat: 2.209 mahasiswa Lulus (60,85%) dan 1.421 mahasiswa DO (39,15%) (rasio 1,55 : 1). Kondisi ini menimbulkan bahaya metodologis yang dikenal sebagai The Accuracy Trap [6]. Model naif yang memprediksi seluruh mahasiswa pasti lulus akan memperoleh akurasi semu 60,85% padahal meluputkan 100% mahasiswa putus studi."
    )
    add_p(
        "Dalam konteks sistem peringatan dini perguruan tinggi, kesalahan False Negative (mahasiswa yang sebenarnya akan DO namun diprediksi Lulus) membawa kerugian fatal karena menutup kesempatan menyelamatkan mahasiswa tersebut. Sebaliknya, kesalahan False Positive (mahasiswa lulus yang terprediksi DO) hanya memicu pemanggilan konseling yang tetap bernilai positif bagi pembinaan mahasiswa. Oleh karena itu, metrik evaluasi diagnostik yang diprioritaskan dihitung melalui persamaan matematis berikut:"
    )

    # Beautiful OMML Equations for Accuracy, Precision, Recall, F1
    p_eq_acc = doc.add_paragraph()
    p_eq_acc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eq_acc.paragraph_format.space_before = Pt(2)
    p_eq_acc.paragraph_format.space_after = Pt(2)
    add_formula_accuracy(p_eq_acc)

    p_eq_prec = doc.add_paragraph()
    p_eq_prec.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eq_prec.paragraph_format.space_before = Pt(2)
    p_eq_prec.paragraph_format.space_after = Pt(2)
    add_formula_precision(p_eq_prec)

    p_eq_rec = doc.add_paragraph()
    p_eq_rec.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eq_rec.paragraph_format.space_before = Pt(2)
    p_eq_rec.paragraph_format.space_after = Pt(2)
    add_formula_recall(p_eq_rec)

    p_eq_f1 = doc.add_paragraph()
    p_eq_f1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_eq_f1.paragraph_format.space_before = Pt(2)
    p_eq_f1.paragraph_format.space_after = Pt(4)
    add_formula_f1(p_eq_f1)

    # PAGE BREAK TO BAB III
    doc.add_page_break()

    # --- BAB III. RESULTS AND DISCUSSION ---
    add_heading_bab("BAB III", "RESULTS AND DISCUSSION")
    add_heading_sub("3.1 Hasil Exploratory Data Analysis (EDA)")
    add_p(
        "Eksplorasi data awal membuktikan adanya ketidakseimbangan kelas pada data definitif (3.630 baris), di mana 2.209 mahasiswa berstatus Graduate (60,85%) dan 1.421 mahasiswa berstatus Dropout (39,15%). Rasio ketidakseimbangan sebesar 1,55:1 ini membuktikan perlunya pembobotan kelas seimbang saat melatih model."
    )
    add_p(
        "Analisis korelasi kurikuler membuktikan bahwa variabel akademik tahun pertama memiliki pengaruh terbesar terhadap kegagalan studi. Mahasiswa yang akhirnya putus studi rata-rata hanya menyelesaikan 3,3 SKS pada semester 1 dan 1,9 SKS pada semester 2, berbanding terbalik dengan mahasiswa lulus yang menyelesaikan rata-rata 5,8 SKS dan 5,6 SKS. Sementara itu, faktor finansial menunjukkan bahwa 86,6% mahasiswa yang menunggak pembayaran SPP berujung pada putus studi."
    )

    eda_fig = "resource/ML/report/figures/academic_disparity.png"
    if os.path.exists(eda_fig):
        p_eda = doc.add_paragraph()
        p_eda.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_eda.paragraph_format.space_before = Pt(2)
        p_eda.paragraph_format.space_after = Pt(2)
        p_eda.add_run().add_picture(eda_fig, width=Inches(3.6))
        add_caption_figure(
            "Gambar 3.1 Disparitas Capaian SKS Kelulusan antara Mahasiswa Graduate dan Dropout"
        )

    add_heading_sub("3.2 Hasil Preprocessing")
    add_p(
        "Penerapan rekayasa fitur menghasilkan empat prediktor rasio akademik baru yang terbebas dari multikolinearitas. Partisi berstrata 3-arah menghasilkan pembagian sampel yang presisi: Data Latih (2.541 sampel, 995 Dropout), Data Validasi (544 sampel, 213 Dropout), dan Data Uji Independen (545 sampel, 213 Dropout). Proporsi kelas Dropout terjaga secara konsisten di angka ~39,1% pada seluruh himpunan data, menjamin ketiadaan bias distribusi antar-partisi."
    )

    add_heading_sub("3.3 Hasil Implementasi Model")
    add_p(
        "Penalaan hyperparameter dilakukan secara ketat pada Data Validasi (544 baris) untuk memilih konfigurasi model paling prima tanpa data leakage. Pada Decision Tree, dieksplorasi kedalaman pohon (max_depth) dari rentang 2 hingga 15. Sedangkan pada KNN, dieksplorasi nilai K (jumlah tetangga) dari 3 hingga 21 dengan pembobotan jarak terbalik (weights='distance')."
    )
    add_p(
        "Kurva validasi pada Gambar 3.2 memperlihatkan karakteristik pembelajaran pohon CART: saat max_depth ditingkatkan dari 2 ke 5, metrik akurasi dan F1-Score melonjak tajam. Namun pada max_depth > 6, model mulai mengalami gejala overfitting di mana varians meningkat dan performa validasi menurun. Kedalaman max_depth = 5 terpilih sebagai titik optimal yang memberikan keseimbangan sempurna antara Recall Dropout tinggi (83,1%) dan F1-Score stabil (80,4%). Pada KNN, nilai K = 11 terpilih sebagai parameter terbaik yang menghasilkan F1-score puncak (78,4%) dan akurasi validasi tertinggi (84,2%)."
    )

    tune_fig = "resource/ML/report/figures/tree_tuning.png"
    if os.path.exists(tune_fig):
        p_tune = doc.add_paragraph()
        p_tune.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_tune.paragraph_format.space_before = Pt(2)
        p_tune.paragraph_format.space_after = Pt(2)
        p_tune.add_run().add_picture(tune_fig, width=Inches(3.6))
        add_caption_figure(
            "Gambar 3.2 Kurva Penalaan Hyperparameter Kedalaman Pohon Decision Tree pada Data Validasi"
        )

    add_heading_sub("3.4 Hasil Evaluasi Model")
    add_p(
        "Setelah parameter optimal terkunci (Decision Tree max_depth=5 dan KNN K=11), kedua model diuji secara independen pada Data Uji Murni (Test Set 545 baris). Data uji ini belum pernah dilihat sama sekali oleh model selama proses pelatihan maupun penalaan parameter, sehingga menjamin objektivitas hasil evaluasi."
    )

    add_caption_table(
        "Tabel 3.1 Perbandingan Kinerja Komparatif Decision Tree vs KNN pada Data Uji Murni (545 Sampel)"
    )
    t_res = doc.add_table(rows=6, cols=4)
    t_res.alignment = WD_TABLE_ALIGNMENT.CENTER
    h_res = [
        "Metrik Evaluasi (Test Set)",
        "Decision Tree (max_depth=5)",
        "KNN (K=11, Distance)",
        "Keterangan Keunggulan",
    ]
    for i, h in enumerate(h_res):
        c = t_res.cell(0, i)
        set_cell_background(c, "E0E0E0")
        set_cell_margins(c, top=50, bottom=50, left=100, right=100)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.font.name = "Times New Roman"
        r.font.size = Pt(9.5)
        r.font.bold = True

    data_res = [
        ("Accuracy", "91,56%", "88,99%", "Decision Tree unggul +2,57%"),
        ("Precision (Dropout)", "90,73%", "88,33%", "Decision Tree unggul +2,40%"),
        ("Recall (Dropout)", "87,32%", "74,65%", "Decision Tree unggul mutlak +12,67%"),
        ("F1-Score (Dropout)", "89,00%", "80,91%", "Decision Tree unggul +8,09%"),
        ("ROC-AUC Score", "0,9458", "0,9304", "Decision Tree unggul +0,0154"),
    ]
    for row_idx, d in enumerate(data_res, start=1):
        for col_idx, val in enumerate(d):
            c = t_res.cell(row_idx, col_idx)
            set_cell_margins(c, top=50, bottom=50, left=100, right=100)
            p = c.paragraphs[0]
            p.alignment = (
                WD_ALIGN_PARAGRAPH.CENTER
                if col_idx in [1, 2]
                else WD_ALIGN_PARAGRAPH.LEFT
            )
            r = p.add_run(val)
            r.font.name = "Times New Roman"
            r.font.size = Pt(9)
            if col_idx == 1:
                r.font.bold = True

    add_heading_sub("3.5 Pembahasan")
    add_p(
        "Tabel perbandingan pada Tabel 3.1 membuktikan secara empiris bahwa Decision Tree keluar sebagai pemenang utama di hampir seluruh metrik kritis. Untuk memahami mengapa Decision Tree jauh lebih superior bagi kepentingan manajerial kampus dibandingkan KNN, kita menelaah distribusi matriks kebingungan (Confusion Matrix) pada Gambar 3.3:"
    )

    cm_fig = "resource/ML/report/figures/confusion_matrices.png"
    if os.path.exists(cm_fig):
        p_cm = doc.add_paragraph()
        p_cm.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cm.paragraph_format.space_before = Pt(2)
        p_cm.paragraph_format.space_after = Pt(2)
        p_cm.add_run().add_picture(cm_fig, width=Inches(3.6))
        add_caption_figure(
            "Gambar 3.3 Matriks Kebingungan (Confusion Matrix) Decision Tree vs KNN pada Data Uji Independen"
        )

    add_p(
        "Berdasarkan Gambar 3.3, dari total 213 mahasiswa berstatus faktual 'Dropout' pada data uji: 1) Decision Tree berhasil mendeteksi 186 mahasiswa (True Positive) dan hanya melewatkan 27 mahasiswa (False Negative = 27); 2) KNN hanya berhasil mendeteksi 159 mahasiswa (True Positive) dan melewatkan 54 mahasiswa berisiko (False Negative = 54). Bagi institusi pendidikan, angka 54 mahasiswa yang gagal terdeteksi oleh KNN adalah kerugian fatal karena mereka tidak akan menerima panggilan konseling dosen wali. Sebaliknya, Decision Tree sukses memangkas separuh angka kegagalan deteksi tersebut sehingga menghasilkan Recall sebesar 87,32%. Hal ini membuktikan bahwa pembobotan biaya (class_weight='balanced') pada Decision Tree berhasil mengatasi ketidakseimbangan kelas tanpa memanipulasi data sintetis SMOTE."
    )

    fi_fig = "resource/ML/report/figures/feature_importance.png"
    if os.path.exists(fi_fig):
        p_fi = doc.add_paragraph()
        p_fi.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_fi.paragraph_format.space_before = Pt(2)
        p_fi.paragraph_format.space_after = Pt(2)
        p_fi.add_run().add_picture(fi_fig, width=Inches(3.5))
        add_caption_figure(
            "Gambar 3.4 Bobot Kepentingan Fitur (Feature Importance) Berdasarkan Pohon Keputusan CART"
        )

    add_p(
        "Berdasarkan Gambar 3.4, tiga pilar penentu kelulusan mahasiswa adalah: 1) Rasio kelulusan SKS tahun pertama ('Curricular units total pass rate') menempati bobot tertinggi (83,27%); 2) Status tunggakan biaya kuliah ('Tuition fees up to date') menjadi fitur non-akademik paling krusial (bobot 4,93%); 3) Beban SKS yang diambil pada semester 2 ('Curricular units 2nd sem enrolled') menempati bobot 2,68%."
    )

    add_p(
        "Simulasi Peringatan Dini pada 794 Mahasiswa Aktif (Enrolled): Model Decision Tree terbaik yang telah dilatih diumpankan ke 794 data mahasiswa aktif."
    )

    rs_fig = "resource/ML/report/figures/risk_segmentation.png"
    if os.path.exists(rs_fig):
        p_rs = doc.add_paragraph()
        p_rs.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_rs.paragraph_format.space_before = Pt(2)
        p_rs.paragraph_format.space_after = Pt(2)
        p_rs.add_run().add_picture(rs_fig, width=Inches(3.4))
        add_caption_figure(
            "Gambar 3.5 Distribusi Hasil Simulasi Segmentasi Risiko pada 794 Mahasiswa Aktif"
        )

    add_p(
        "Hasil simulasi pada Gambar 3.5 membuktikan nilai guna manajerial nyata bagi perguruan tinggi: sistem berhasil menemukan 362 mahasiswa aktif (45,59%) yang berada di zona merah risiko tinggi (intervensi mendesak), 142 mahasiswa (17,88%) pada risiko sedang (pendampingan dosen wali), dan 290 mahasiswa (36,52%) pada risiko rendah (jalur reguler aman)."
    )

    # PAGE BREAK TO BAB IV
    doc.add_page_break()

    # --- BAB IV. CONCLUSION ---
    add_heading_bab("BAB IV", "CONCLUSION")
    add_heading_sub("4.1 Kesimpulan")
    add_p(
        "Berdasarkan serangkaian proses komputasi saintifik berpedoman metodologi CRISP-DM yang dieksekusi dari tahap formulasi biner, rekayasa fitur rasio, partisi 3-arah, hingga pengujian murni, ditarik kesimpulan komparatif sebagai berikut:"
    )
    add_p(
        "1. Kemenangan Mutlak Decision Tree: Model Decision Tree (max_depth=5) dinobatkan sebagai pemenang utama atas K-Nearest Neighbors (K=11). Decision Tree unggul di metrik Akurasi (91,56% vs 88,99%), ROC-AUC (0,9458 vs 0,9304), dan terutama pada metrik paling kritis yaitu Recall Dropout (87,32% vs 74,65%). Decision Tree hanya meluputkan 27 kasus DO berbanding 54 kasus pada KNN."
    )
    add_p(
        "2. Keunggulan White-Box vs Black-Box: Selain unggul secara metrik statistik, Decision Tree menyediakan aturan keputusan hierarkis konkret yang mudah dipahami dosen wali, sedangkan KNN bekerja sebagai 'black box' berbasis jarak yang sulit ditelusuri alasan logis di balik rekomendasinya."
    )
    add_p(
        "3. Keberhasilan Validasi Bebas Leakage: Penerapan partisi 3-arah berstrata (70:15:15) dan Dual Preprocessing Pipeline sukses melindungi model dari bias data leakage dan membuktikan bahwa penanganan outlier usia (jalur M23) secara tepat mampu meningkatkan daya generalisasi model."
    )

    add_heading_sub("4.2 Saran")
    add_p(
        "Hasil temuan empiris proyek akhir ini merekomendasikan tiga pilar kebijakan strategis bagi pengelola perguruan tinggi:"
    )
    add_p(
        "1. SOP Intervensi Finansial Cepat Tanggap: Mengingat tunggakan SPP memicu angka DO hingga 86,6%, universitas disarankan membentuk skema restrukturisasi cicilan SPP otomatis dan bantuan beasiswa darurat sebelum batas akhir registrasi semester ditutup, khususnya bagi 362 mahasiswa aktif di zona merah."
    )
    add_p(
        "2. Program Pendampingan Mahasiswa Dewasa Jalur M23: Mahasiswa pendaftaran usia dewasa (>25 tahun) terbukti memiliki kerentanan atrisi tinggi akibat konflik peran kerja dan keluarga. Kampus perlu menyediakan fleksibilitas jam konsultasi akademik malam hari serta program bimbingan adaptasi belajar khusus."
    )
    add_p(
        "3. Sistem Monitoring Dini Terintegrasi (Dashboard Kampus): Mengintegrasikan model Decision Tree ke dalam Sistem Informasi Akademik (SIAKAD) kampus sehingga dosen wali menerima notifikasi otomatis apabila mahasiswa bimbingannya tidak lulus lebih dari separuh beban SKS di semester 1."
    )
    add_p(
        "Saran Pengembangan Sistem Selanjutnya: 1) Integrasi Data Aktivitas LMS Real-Time: Menghubungkan model dengan log aktivitas mahasiswa pada Learning Management System (LMS seperti Moodle atau Canvas); 2) Eksplorasi Model Ensemble Berbobot: Mengeksplorasi algoritma ensemble seperti Random Forest atau XGBoost dengan teknik kalibrasi probabilitas."
    )

    # PAGE BREAK TO DAFTAR PUSTAKA
    doc.add_page_break()

    # --- DAFTAR PUSTAKA (THE USER'S EXACT 7 PHYSICAL REFERENCES WITH LIVE CLICKABLE HYPERLINKS) ---
    add_heading_bab("DAFTAR PUSTAKA")

    physical_refs = [
        (
            "[1]",
            'M. V. Martins, D. Tolledo, J. Machado, L. M. T. Baptista, and V. Realinho, "Early prediction of student\'s performance in higher education: A case study," in Trends and Innovations in Information Systems and Technologies (WorldCIST 2021), Advances in Intelligent Systems and Computing, vol. 1367, pp. 166–175, Springer, Cham, 2021. ',
            "https://doi.org/10.1007/978-3-030-72660-7_16",
            "DOI: 10.1007/978-3-030-72660-7_16.",
        ),
        (
            "[2]",
            'C. Romero and S. Ventura, "Educational data mining: A review of the state of the art," IEEE Transactions on Systems, Man, and Cybernetics, Part C (Applications and Reviews), vol. 40, no. 6, pp. 601–618, Nov. 2010. ',
            "https://doi.org/10.1109/TSMCC.2010.2053532",
            "DOI: 10.1109/TSMCC.2010.2053532.",
        ),
        (
            "[3]",
            "L. Breiman, J. H. Friedman, R. A. Olshen, and C. J. Stone, Classification and Regression Trees, 1st ed. Belmont, CA: Wadsworth International Group, 1984.",
            None,
            None,
        ),
        (
            "[4]",
            'T. M. Cover and P. E. Hart, "Nearest neighbor pattern classification," IEEE Transactions on Information Theory, vol. 13, no. 1, pp. 21–27, Jan. 1967. ',
            "https://doi.org/10.1109/TIT.1967.1053964",
            "DOI: 10.1109/TIT.1967.1053964.",
        ),
        (
            "[5]",
            'R. Wirth and J. Hipp, "CRISP-DM: Towards a standard process model for data mining," in Proceedings of the 4th International Conference on the Practical Applications of Knowledge Discovery and Data Mining (PADD 2000), Manchester, UK, 2000, pp. 29–39.',
            None,
            None,
        ),
        (
            "[6]",
            'H. He and E. A. Garcia, "Learning from imbalanced data," IEEE Transactions on Knowledge and Data Engineering, vol. 21, no. 9, pp. 1263–1284, Sept. 2009. ',
            "https://doi.org/10.1109/TKDE.2008.239",
            "DOI: 10.1109/TKDE.2008.239.",
        ),
        (
            "[7]",
            'F. Pedregosa et al., "Scikit-learn: Machine learning in Python," Journal of Machine Learning Research, vol. 12, pp. 2825–2830, Nov. 2011. ',
            "https://jmlr.org/papers/v12/pedregosa11a.html",
            "Tautan: https://jmlr.org/papers/v12/pedregosa11a.html.",
        ),
    ]

    for num, ref_prefix, url, url_text in physical_refs:
        p_ref = doc.add_paragraph()
        p_ref.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_ref.paragraph_format.space_before = Pt(2)
        p_ref.paragraph_format.space_after = Pt(2)
        p_ref.paragraph_format.line_spacing = 1.15
        p_ref.paragraph_format.left_indent = Inches(0.3937)
        p_ref.paragraph_format.first_line_indent = Inches(-0.3937)

        r_num = p_ref.add_run(f"{num} ")
        r_num.font.name = "Times New Roman"
        r_num.font.size = Pt(11)
        r_num.font.bold = True

        r_txt = p_ref.add_run(ref_prefix)
        r_txt.font.name = "Times New Roman"
        r_txt.font.size = Pt(11)

        if url and url_text:
            add_hyperlink(p_ref, url, url_text)

    # PAGE BREAK TO LAMPIRAN
    doc.add_page_break()

    # --- LAMPIRAN ---
    add_heading_bab("LAMPIRAN")
    add_heading_sub("Lampiran 1. Tautan Dataset Penelitian")
    p_l1 = add_p(
        "Dataset sekunder bersumber dari UCI Machine Learning Repository:\nTautan Repositori: ",
        space_after=1,
    )
    add_hyperlink(
        p_l1,
        "https://archive.ics.uci.edu/dataset/697/predict+students+dropout+and+academic+success",
        "https://archive.ics.uci.edu/dataset/697/predict+students+dropout+and+academic+success",
    )
    r_l1_end = p_l1.add_run(
        "\nSitasi Acuan: Martins, M. V., Tolledo, D., Machado, J., Baptista, L. M. T., & Realinho, V. (2021) [1]."
    )
    r_l1_end.font.name = "Times New Roman"
    r_l1_end.font.size = Pt(12)

    add_heading_sub("Lampiran 2. Cuplikan Kode Sumber (Source Code)")
    add_p(
        "Implementasi lengkap kode Python tersedia dalam repositori lokal notebook/ML/Report.ipynb. Cuplikan logika pembentukan Dual Preprocessing Pipeline disajikan di bawah ini:",
        space_after=1,
    )

    code_ex = (
        "# Dual Preprocessing Pipeline Bebas Leakage (Scikit-Learn [7])\n"
        "from sklearn.tree import DecisionTreeClassifier\n"
        "from sklearn.neighbors import KNeighborsClassifier\n"
        "from sklearn.preprocessing import StandardScaler\n\n"
        "# 1. Pipeline Decision Tree (Skala Asli, class_weight='balanced' [3])\n"
        "dt_model = DecisionTreeClassifier(max_depth=5, class_weight='balanced', random_state=42).fit(X_train, y_train)\n\n"
        "# 2. Pipeline KNN (StandardScaler Terstandarisasi Murni Data Latih [4])\n"
        "scaler = StandardScaler()\n"
        "knn_model = KNeighborsClassifier(n_neighbors=11, weights='distance').fit(scaler.fit_transform(X_train), y_train)\n"
    )
    add_code_snippet(code_ex)

    add_heading_sub("Lampiran 3. Dokumentasi Hasil Eksperimen Numerik")
    add_p(
        "Tabel evaluasi numerik lengkap hasil inferensi pada 545 data uji independen membuktikan keunggulan Decision Tree pada metrik Recall (87,32% vs 74,65%) dan skor ROC-AUC (0,9458 vs 0,9304).",
        space_after=1,
    )

    add_heading_sub("Lampiran 4. Dokumentasi Visualisasi")
    add_p(
        "Seluruh visualisasi grafik beresolusi tinggi (300 DPI) telah dikompilasi dalam direktori resource/ML/report/figures/, meliputi grafik analisis korelasi akademik, penalaan pohon keputusan dan KNN, kurva ROC komparatif, matriks kebingungan, bobot kepentingan fitur, serta visualisasi segmentasi risiko 794 mahasiswa aktif.",
        space_after=1,
    )

    # Save to the canonical report deliverable location
    target_docx = "resource/ML/report/Laporan-Akhir-ML-230411100197.docx"
    doc.save(target_docx)
    print(f"Report successfully generated at: {target_docx}")


if __name__ == "__main__":
    build_complete_report()
