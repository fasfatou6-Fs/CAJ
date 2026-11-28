from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

AVERTISSEMENT = (
    "Ce rapport est une aide à l'analyse générée automatiquement. Il ne constitue pas une décision "
    "juridique et doit être vérifié par un professionnel du droit."
)


def _p(txt, style):
    return Paragraph(escape(str(txt)), style)


def generer_rapport_pdf(dossier, donnees: dict) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm, title=f"Rapport CAJ - {dossier.titre}")
    ss = getSampleStyleSheet()
    h1, h2, body = ss["Title"], ss["Heading2"], ss["BodyText"]
    petit = ParagraphStyle("petit", parent=body, fontSize=8, textColor=colors.grey)
    audit = donnees.get("audit", {})
    ent = donnees.get("entites_extraites", {})
    el = [_p("Rapport d'audit juridique", h1),
          _p(f"Dossier : {dossier.titre} — {dossier.get_domaine_display()}", body),
          _p(f"Généré le {dossier.analyses.first().date_analyse:%d/%m/%Y %H:%M}", petit),
          Spacer(1, 8), _p(AVERTISSEMENT, petit)]

    def liste(titre, items):
        el.append(_p(titre, h2))
        if not items:
            el.append(_p("Aucun élément.", body))
        for i in items:
            el.append(_p(f"• {i}", body))

    el.append(_p("Synthèse", h2))
    el.append(_p(audit.get("observations") or "Non renseigné.", body))

    el.append(_p("Informations extraites", h2))
    rows = [[k.capitalize(), ", ".join(v) or "-"] for k, v in ent.items() if k != "faits"]
    if rows:
        t = Table([[_p(a, body), _p(b, body)] for a, b in rows], colWidths=[3.5 * cm, 13 * cm])
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        el.append(t)
    liste("Faits", ent.get("faits", []))

    el.append(_p("Incohérences potentielles", h2))
    for inc in donnees.get("incoherences", []):
        el.append(_p(f"{inc.get('titre', '')} (gravité : {inc.get('gravite', 'n/d')})", body))
        el.append(_p(inc.get("description", ""), body))
        for r in inc.get("references_documentaires", []):
            el.append(_p(f"   Source : {r.get('document_nom', '')}, {r.get('page_ou_passage', '')} — « {r.get('extrait', '')} »", petit))
    if not donnees.get("incoherences"):
        el.append(_p("Aucune incohérence détectée.", body))

    liste("Points favorables", audit.get("points_favorables_salarie", []))
    liste("Points défavorables", audit.get("points_defavorables_salarie", []))
    liste("Risques", audit.get("risques", []))
    liste("Pièces manquantes", audit.get("pieces_manquantes", []))
    liste("Pistes de vérification", audit.get("recommandations", []))

    el.append(_p("Sources juridiques", h2))
    for s in donnees.get("sources_juridiques", []):
        el.append(_p(f"{s.get('titre', '')} — {s.get('article', '')} ({s.get('reference', '')}). "
                     f"Version : {s.get('version', 'n/d')}. Vérifié le {s.get('date_verification', 'n/d')}. {s.get('url', '')}", body))
    if not donnees.get("sources_juridiques"):
        el.append(_p("Aucune source.", body))

    def pied(canvas, d):
        canvas.setFont("Helvetica", 8)
        canvas.drawString(2 * cm, 1.2 * cm, "CAJ - aide à l'analyse, vérification humaine requise")
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {d.page}")

    doc.build(el, onFirstPage=pied, onLaterPages=pied)
    return buf.getvalue()
