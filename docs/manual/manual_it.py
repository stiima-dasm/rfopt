"""Builds docs/rfopt_manuale.pdf. Run figures_it.py first. Requires reportlab and matplotlib."""
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, PageBreak, PageTemplate,
                                Paragraph, Preformatted, Spacer, Table, TableStyle, NextPageTemplate)
from reportlab.platypus.tableofcontents import TableOfContents

import os
import matplotlib
D = os.path.join(matplotlib.get_data_path(), "fonts", "ttf") + os.sep
HERE = os.path.dirname(os.path.abspath(__file__))
FIGDIR = os.path.join(HERE, "fig")
pdfmetrics.registerFont(TTFont("Sans", D + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("Sans-B", D + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Sans-I", D + "DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("Sans-BI", D + "DejaVuSans-BoldOblique.ttf"))
pdfmetrics.registerFont(TTFont("Mono", D + "DejaVuSansMono.ttf"))
pdfmetrics.registerFontFamily("Sans", normal="Sans", bold="Sans-B", italic="Sans-I", boldItalic="Sans-BI")

INK = colors.HexColor("#1f2933")
MUTED = colors.HexColor("#616e7c")
ACC = colors.HexColor("#1d4ed8")
CODEBG = colors.HexColor("#f3f4f6")
RULE = colors.HexColor("#d2d6dc")
NOTEBG = colors.HexColor("#eef2ff")

body = ParagraphStyle("body", fontName="Sans", fontSize=10, leading=14.5, textColor=INK, alignment=TA_JUSTIFY, spaceAfter=6, allowWidows=0, allowOrphans=0)
small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=11.5, textColor=MUTED, alignment=TA_CENTER, spaceAfter=10)
bullet = ParagraphStyle("bullet", parent=body, leftIndent=14, bulletIndent=4, spaceAfter=3)
h1 = ParagraphStyle("h1", fontName="Sans-B", fontSize=16, leading=20, textColor=ACC, spaceBefore=6, spaceAfter=10, keepWithNext=1)
h2 = ParagraphStyle("h2", fontName="Sans-B", fontSize=12, leading=15, textColor=INK, spaceBefore=10, spaceAfter=5, keepWithNext=1)
lead = ParagraphStyle("lead", parent=body, keepWithNext=1)
cell = ParagraphStyle("cell", fontName="Sans", fontSize=8.6, leading=11, textColor=INK)
cellb = ParagraphStyle("cellb", parent=cell, fontName="Sans-B")
code = ParagraphStyle("code", fontName="Mono", fontSize=8.2, leading=10.6, textColor=INK)
note = ParagraphStyle("note", parent=body, fontSize=9.3, leading=13, spaceAfter=0)


class Doc(BaseDocTemplate):
    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
            lvl = 0 if f.style.name == "h1" else 1
            key = "h%d" % id(f)
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(f.getPlainText(), key, level=lvl, closed=lvl > 0)
            self.notify("TOCEntry", (lvl, f.getPlainText(), self.page, key))


def footer(c, d):
    c.saveState()
    c.setFont("Sans", 8)
    c.setFillColor(MUTED)
    c.drawString(20 * mm, 12 * mm, "rfopt 0.1.0 — Manuale d'uso")
    c.drawRightString(190 * mm, 12 * mm, str(d.page))
    c.setStrokeColor(RULE)
    c.line(20 * mm, 16 * mm, 190 * mm, 16 * mm)
    c.restoreState()


def P(t, s=body):
    return Paragraph(t, s)


def L(t):
    return Paragraph(t, lead)


def B(items):
    return [Paragraph(t, bullet, bulletText="•") for t in items]


def C(text):
    t = Table([[Preformatted(text.strip("\n"), code)]], colWidths=[170 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CODEBG), ("BOX", (0, 0), (-1, -1), 0.4, RULE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return KeepTogether([t, Spacer(1, 8)])


def NOTE(t):
    tb = Table([[Paragraph(t, note)]], colWidths=[170 * mm])
    tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NOTEBG), ("LINEBEFORE", (0, 0), (0, -1), 2.5, ACC),
                            ("LEFTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, -1), 6),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return KeepTogether([tb, Spacer(1, 8)])


def T(rows, widths, header=True):
    data = [[Paragraph(str(c), cellb if (header and i == 0) else cell) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1 if header else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.4, RULE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), CODEBG))
    t.setStyle(TableStyle(st))
    return KeepTogether([t, Spacer(1, 9)])


def FIG(path, w_mm, caption):
    from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(path).getSize()
    img = Image(path, width=w_mm * mm, height=w_mm * mm * ih / iw)
    return KeepTogether([img, Spacer(1, 3), Paragraph(caption, small)])


S = []
# ------------------------------------------------------------------ cover
S += [Spacer(1, 55 * mm),
      Paragraph("rfopt", ParagraphStyle("t", fontName="Sans-B", fontSize=38, leading=44, textColor=ACC)),
      Paragraph("Manuale d'uso", ParagraphStyle("t2", fontName="Sans", fontSize=20, leading=26, textColor=INK)),
      Spacer(1, 8 * mm),
      Paragraph("Ottimizzazione di Random Forest con vincoli lineari e certificato di ottimalità",
                ParagraphStyle("t3", fontName="Sans", fontSize=12.5, leading=17, textColor=MUTED)),
      Spacer(1, 60 * mm),
      Paragraph("Versione 0.1.0 · novembre 2026<br/>Marco Leonesio — CNR-STIIMA",
                ParagraphStyle("t4", fontName="Sans", fontSize=10, leading=15, textColor=INK)),
      Spacer(1, 6 * mm),
      Paragraph("Il metodo è descritto in M. Leonesio, L. Fagiano, <i>A scalable, approximate optimization approach "
                "for random forests under polytopic constraints</i>, Information Sciences 746 (2026) 123435. "
                "Questo manuale ne riassume le idee in forma operativa e descrive le estensioni introdotte nel tool.",
                ParagraphStyle("t5", fontName="Sans", fontSize=8.8, leading=12.5, textColor=MUTED)),
      NextPageTemplate("main"), PageBreak()]

toc = TableOfContents()
toc.levelStyles = [ParagraphStyle("toc1", fontName="Sans-B", fontSize=10, leading=16, leftIndent=0),
                   ParagraphStyle("toc2", fontName="Sans", fontSize=9.3, leading=13.5, leftIndent=14, textColor=INK)]
S += [Paragraph("Indice", ParagraphStyle("ti", parent=h1)), toc, PageBreak()]

# ------------------------------------------------------------------ 1
S += [P("1. A cosa serve", h1),
      P("Spesso un processo industriale viene modellato con una <b>Random Forest</b> (RF) addestrata su dati "
        "sperimentali: per esempio la rugosità di un pezzo in funzione dei parametri di lavorazione. Una volta "
        "addestrato il modello, la domanda naturale è: <i>quali parametri danno il risultato migliore, rispettando "
        "i limiti della macchina e i vincoli di processo?</i>"),
      P("Rispondere non è banale. La predizione di una RF è una funzione <b>a gradini</b>: il gradiente è nullo "
        "quasi ovunque, quindi i metodi basati sulle derivate non funzionano. Gli ottimizzatori black-box "
        "(differential evolution, MADS, CMA-ES) funzionano, ma richiedono migliaia di valutazioni e non dicono "
        "quanto si è lontani dall'ottimo. Le formulazioni esatte a variabili intere (MILP) crescono con il numero "
        "di foglie e diventano ingestibili per foreste di centinaia di alberi."),
      P("<b>rfopt</b> sfrutta la struttura della foresta e i dati con cui è stata addestrata. In tre passi:"),
      *B(["<b>Euristica</b>: individua le zone dove molti alberi sono contemporaneamente al loro minimo e genera "
          "poche decine di punti candidati;",
          "<b>Raffinamento</b>: migliora i candidati migliori con ricerche esatte lungo rette;",
          "<b>Certificato</b>: calcola un limite inferiore garantito del vero ottimo, e quindi il <i>gap</i> "
          "tra la soluzione trovata e il meglio possibile."]),
      Spacer(1, 6),
      FIG(os.path.join(FIGDIR, "fig_flow.png"), 165, "Figura 1 – Il flusso di lavoro di rfopt."),
      L("Il problema risolto è"),
      C("min (oppure max)   R(x)\n"
        "con                lb ≤ x ≤ ub,   A_ub·x ≤ b_ub,   A_eq·x = b_eq,   x_i = v_i (variabili fisse)"),
      P("dove R(x) è la predizione della foresta. Il risultato è il punto migliore trovato, il suo valore, il "
        "limite inferiore certificato (superiore se si massimizza) e il gap. Il punto trovato non è garantito "
        "essere l'ottimo globale: il gap è la misura onesta della sua qualità."),
      ]

# ------------------------------------------------------------------ 2
S += [P("2. Installazione", h1),
      L("Servono Python 3.10 o successivo, numpy, scipy e scikit-learn (versione 1.0 o successiva); pandas è "
        "facoltativo ma comodo. Dalla cartella del progetto:"),
      C('pip install -e ".[test]"      # installazione modificabile, con pytest e pandas\n'
        "pytest tests                  # deve terminare con: 11 passed"),
      P("Con l'opzione <font name='Mono'>-e</font> le modifiche ai sorgenti in <font name='Mono'>src/rfopt</font> "
        "hanno effetto subito, senza reinstallare. Il tool è indipendente dalla versione di scikit-learn usata "
        "per addestrare il modello: per modelli salvati con versioni vecchie basta caricarli nell'ambiente con cui "
        "sono stati salvati (vedi sezione 9)."),
      ]

# ------------------------------------------------------------------ 3
S += [P("3. Primo esempio", h1),
      L("Un modello di processo con quattro parametri: si cerca il minimo con la velocità limitata a [0,1; 0,9], "
        "un vincolo lineare tra velocità e avanzamento e l'angolo bloccato a 0,45."),
      C('''import numpy as np, pandas as pd
from sklearn.ensemble import RandomForestRegressor
from rfopt import ForestOptimizer

rng = np.random.default_rng(0)
X = pd.DataFrame(rng.uniform(0, 1, (500, 4)), columns=["speed", "feed", "depth", "angle"])
y = ((X - [0.3, 0.6, 0.5, 0.4]) ** 2).sum(axis=1) + 0.05 * rng.normal(size=500)
rf = RandomForestRegressor(500, random_state=0).fit(X, y)

opt = ForestOptimizer(
    rf, X, y,
    bounds={"speed": (0.1, 0.9)},             # le altre variabili: intervallo dei dati
    A_ub=[[1.0, 1.0, 0.0, 0.0]], b_ub=[0.8],  # speed + feed <= 0.8
    fixed={"angle": 0.45},                    # variabile bloccata
)
res = opt.solve(M=10)
print(res.summary())'''),
      L("L'output è:"),
      C('''rfopt result (minimisation)
  objective          : 0.0263913
  certified lower bound: -0.0078564
  gap (abs / rel)    : 0.03425 / 130 %
  trees at their own optimum: 46.2 %
  heuristic objective: 0.0376402
  candidates / evals : 88 / 99
  time [s]           : setup 0.175, heuristic 0.373, polish 0.149, certificate 0.000
  x* =
                    speed = 0.172911
                     feed = 0.626616
                    depth = 0.497406
                    angle = 0.45'''),
      P("Si legge così: il punto trovato vale 0,026; nessun punto ammissibile può valere meno di −0,008; la "
        "distanza massima dall'ottimo vero è quindi 0,034. L'euristica da sola dava 0,038, il raffinamento l'ha "
        "portata a 0,026. In tutto sono servite 99 valutazioni della foresta e meno di un secondo. Il gap relativo "
        "(130 %) qui è fuorviante perché l'obiettivo è vicino a zero: in questi casi conta il gap assoluto, da "
        "confrontare con l'errore del modello (sezione 6)."),
      ]

# ------------------------------------------------------------------ 4
S += [P("4. Definire il problema", h1),
      P("4.1 Modello e dati", h2),
      P("Il modello può essere un <font name='Mono'>RandomForestRegressor</font>, un "
        "<font name='Mono'>ExtraTreesRegressor</font> o una lista di <font name='Mono'>DecisionTreeRegressor</font> "
        "già addestrati, con una sola uscita. Insieme al modello vanno passati <b>i dati di training, nello stesso "
        "ordine usato per l'addestramento</b>. Il motivo è che il metodo ha bisogno di sapere quali campioni ha "
        "visto ciascun albero (il suo campione bootstrap), e scikit-learn lo ricostruisce dagli indici delle righe. "
        "rfopt verifica la coerenza: se X non è il training set, o le righe sono state riordinate, emette un "
        "avviso e tratta tutti i campioni come visti da tutti gli alberi. Il risultato resta valido, ma "
        "l'euristica perde efficacia. In pratica: se si è usato <font name='Mono'>train_test_split</font>, vanno "
        "passati esattamente <font name='Mono'>X_train, y_train</font>."),
      P("Se <font name='Mono'>X</font> è un DataFrame, le variabili si possono indicare per nome in "
        "<font name='Mono'>bounds</font> e <font name='Mono'>fixed</font>, e il risultato le riporta per nome "
        "(<font name='Mono'>res.x_dict</font>). Se <font name='Mono'>y</font> non è disponibile si può passare "
        "<font name='Mono'>None</font>: i campioni vengono ordinati in base alla predizione della foresta."),
      P("4.2 Limiti sulle variabili", h2),
      L("Se non si specifica nulla, ogni variabile è limitata all'intervallo dei dati di training. È una scelta "
        "prudente: fuori da quell'intervallo la foresta non ha informazione e la sua predizione resta costante. "
        "I limiti si possono dare in quattro forme equivalenti:"),
      C('''bounds=(lb, ub)                         # due vettori
bounds=[[0, 1], [2, 5], [10, 20]]       # una riga (lb, ub) per variabile, array (d, 2)
bounds={"speed": (0.1, 0.9)}            # per nome o indice; le altre: intervallo dei dati
bounds=scipy.optimize.Bounds(lb, ub)'''),
      P("4.3 Vincoli lineari", h2),
      P("Le disuguaglianze si scrivono come <font name='Mono'>A_ub·x ≤ b_ub</font>, le uguaglianze come "
        "<font name='Mono'>A_eq·x = b_eq</font>; in alternativa si può passare un "
        "<font name='Mono'>scipy.optimize.LinearConstraint</font> (o una lista) nella forma lb ≤ A·x ≤ ub. "
        "Molti vincoli di processo diventano lineari con un piccolo trucco: un rapporto x<sub>1</sub>/x<sub>2</sub> ≤ 2, "
        "con x<sub>2</sub> &gt; 0, equivale a x<sub>1</sub> − 2·x<sub>2</sub> ≤ 0."),
      C('''# avanzamento <= 2 * profondità   ->   feed - 2*depth <= 0
opt = ForestOptimizer(rf, X, y, A_ub=[[0, 1, -2, 0]], b_ub=[0])

# somma di due parametri fissata
from scipy.optimize import LinearConstraint
opt = ForestOptimizer(rf, X, y, constraints=LinearConstraint([[1, 1, 0, 0]], 0.8, 0.8))'''),
      P("4.4 Variabili fisse e massimizzazione", h2),
      P("Le variabili da tenere bloccate (un materiale, un utensile, un parametro che non si vuole toccare) si "
        "passano con <font name='Mono'>fixed={nome: valore}</font>; anche una variabile con lb = ub è considerata "
        "fissa. Internamente uguaglianze e variabili fisse vengono eliminate riducendo la dimensione del problema. "
        "Per massimizzare basta <font name='Mono'>sense=\"max\"</font>: valori e bound vengono riportati nella "
        "convenzione dell'utente (il bound diventa superiore)."),
      ]

# ------------------------------------------------------------------ 5
S += [P("5. Come funziona", h1),
      P("5.1 Una foresta è una funzione a gradini", h2),
      P("Ogni albero divide lo spazio delle variabili in scatole allineate agli assi, le <b>foglie</b>; dentro una "
        "foglia la predizione dell'albero è costante. La foresta fa la media degli alberi, quindi è anch'essa "
        "costante a tratti, con moltissimi gradini piccoli. Due conseguenze guidano tutto il metodo: il minimo "
        "non è un punto isolato ma un'intera regione (un'intersezione di foglie), e ogni albero ha un suo minimo, "
        "che in generale non si trova dove la foresta è minima."),
      FIG(os.path.join(FIGDIR, "fig_steps.png"), 160,
          "Figura 2 – Una foresta di 4 alberi in una dimensione. Ogni albero (grigio) è una funzione a gradini, "
          "la foresta (blu) ne è la media. La linea rossa è il limite inferiore della sezione 5.6."),
      P("5.2 L'idea: cercare dove gli alberi sono al loro minimo", h2),
      P("Nel caso classico (foglie con un solo campione, cioè alberi completamente sviluppati) ogni foglia vale "
        "esattamente il target del campione che contiene. Il minimo di un albero è quindi la foglia del "
        "<b>miglior campione che l'albero ha visto</b>. Qui entra il bootstrap: ogni albero vede circa il 63 % "
        "dei campioni. Il campione migliore dell'intero dataset viene quindi visto da circa il 63 % degli alberi, "
        "e per tutti questi è il minimo. Il secondo campione è il minimo per circa il 63 % dei rimanenti (il 23 % "
        "circa del totale), e così via. Dopo M campioni la quota di alberi coperti è circa 1 − 0,37<super>M</super>: "
        "il 98 % con M = 4, oltre il 99,99 % con M = 10. È il contenuto del Teorema 1 dell'articolo, ed è il motivo "
        "per cui bastano pochi campioni."),
      P("Per ciascuno di questi <b>campioni ancora</b> si intersecano le foglie che lo contengono: dentro "
        "l'intersezione tutti gli alberi coinvolti valgono il loro minimo. Come candidato si prende il "
        "<b>centro analitico</b> della regione, cioè il punto che massimizza la somma dei logaritmi delle distanze "
        "dai bordi: è il punto più &quot;interno&quot;, lontano dalle soglie degli alberi e quindi robusto. Tutti i candidati "
        "vengono valutati sulla foresta e si tiene il migliore."),
      P("5.3 Con i vincoli", h2),
      P("Se ci sono vincoli, l'intersezione delle foglie può cadere fuori dalla regione ammissibile F. Un campione "
        "è considerato <b>compatibile</b> se almeno una delle sue foglie interseca F e, in più, l'intersezione "
        "interseca F oppure il campione dista da F meno di ε. Per ogni campione compatibile si generano: il centro "
        "analitico dell'intersezione ∩ F, il campione stesso (se ammissibile) o la sua proiezione su F, e fino a "
        "<font name='Mono'>n_proj</font> proiezioni sulle singole foglie ∩ F."),
      P("Le distanze sono calcolate in una metrica normalizzata (ogni variabile divisa per il suo intervallo nei "
        "dati), così variabili con unità diverse sono confrontabili. Per default ε è la distanza minima tra due "
        "campioni di training (la regola dell'articolo); gli spostamenti obbligati sulle variabili fisse non "
        "contano nella distanza."),
      FIG(os.path.join(FIGDIR, "fig_2d.png"), 125,
          "Figura 3 – Esempio in due variabili con il vincolo x<sub>1</sub> + x<sub>2</sub> ≤ 0,4 e un solo campione "
          "ancora (stella), che cade fuori da F. Il riquadro tratteggiato è l'intersezione delle foglie ottime degli "
          "alberi che il campione rappresenta; il suo centro analitico ristretto a F è il candidato (quadrato). "
          "Il raffinamento porta alla soluzione finale (croce)."),
      P("5.4 Foglie con più campioni: l'ancoraggio alla foglia", h2),
      P("Se gli alberi non sono completamente sviluppati (per esempio <font name='Mono'>min_samples_leaf</font> "
        "&gt; 1 o profondità limitata) una foglia vale la media dei campioni che contiene, e la foglia più bassa "
        "di un albero può non contenere il suo campione migliore. Per questo rfopt per default "
        "(<font name='Mono'>anchor=\"leaf\"</font>) parte dalla foglia ottima di ogni albero tra quelle che "
        "intersecano F, sceglie come rappresentante il miglior campione che vi cade, raggruppa gli alberi con "
        "lo stesso rappresentante e ne interseca le foglie ottime. I campioni vengono visitati in ordine di numero "
        "di alberi rappresentati."),
      P("Con foglie unitarie e senza vincoli questa regola coincide con quella dell'articolo, che resta "
        "disponibile con <font name='Mono'>anchor=\"sample\"</font>. Con i vincoli il vantaggio è netto, perché i "
        "vincoli entrano già nella scelta delle foglie (sezione 8). I Teoremi 1 e 2 dell'articolo valgono però "
        "solo per foglie unitarie: con foglie più grandi il metodo resta corretto, ma la sua giustificazione è "
        "empirica."),
      P("5.5 Raffinamento con ricerche di linea esatte", h2),
      P("Lungo una retta x + t·v la foresta è una funzione a gradini di una sola variabile t. rfopt ne calcola "
        "il profilo <b>esatto</b>: attraversa tutti gli alberi insieme, spezza il segmento ammissibile a ogni "
        "soglia che la retta incontra e somma i contributi. Così trova il minimo globale lungo quella retta senza "
        "campionare, e si sposta sul tratto migliore."),
      FIG(os.path.join(FIGDIR, "fig_line.png"), 155,
          "Figura 4 – Profilo esatto di una foresta di 100 alberi lungo una retta in tre dimensioni."),
      P("Le direzioni provate sono le variabili libere, le stesse direzioni proiettate sui vincoli attivi (per "
        "scivolare lungo un vincolo obliquo) e alcune direzioni casuali; si ripete finché nessuna direzione "
        "migliora, partendo dai migliori candidati dell'euristica. Ogni singola ricerca è esatta, ma nel complesso "
        "il raffinamento è una ricerca locale: può fermarsi in un punto da cui nessuna direzione singola migliora. "
        "Solo quando F è unidimensionale (per esempio d − 1 variabili fisse) una ricerca dà l'ottimo globale. Il "
        "raffinamento non sostituisce l'euristica: ne ha bisogno per partire dalla zona giusta."),
      P("5.6 Il certificato: lower bound e gap", h2),
      P("Per ogni albero si trova la foglia di valore minimo tra quelle che intersecano F (con test sulle scatole "
        "e, solo se serve, un piccolo problema di programmazione lineare). La media pesata di questi minimi è un "
        "<b>limite inferiore garantito</b>: nessun punto di F può far valere a ogni albero meno del suo minimo. Il "
        "gap = R(x*) − LB dice quindi di quanto, al massimo, la soluzione trovata è lontana dall'ottimo vero."),
      P("Il bound è esatto solo se esiste un punto in cui tutti gli alberi sono al loro minimo. Con il bootstrap "
        "questo di solito non succede (figura 2: i minimi dei singoli alberi stanno in posti diversi), quindi il "
        "bound è spesso largo e il gap sovrastima l'errore vero. Diventa invece stretto quando gli alberi sono più "
        "lisci (foglie grandi) o concordi. Un caso notevole: con ExtraTrees nella configurazione di default "
        "(senza bootstrap, foglie unitarie) ogni albero ha il suo minimo nel campione migliore, il gap è zero e "
        "l'ottimo è dimostrato. Un modello di questo tipo, però, non propone mai combinazioni nuove: il suo ottimo "
        "è sempre il miglior punto osservato."),
      ]

# ------------------------------------------------------------------ 6
S += [P("6. Leggere i risultati", h1),
      L("<font name='Mono'>solve()</font> restituisce un oggetto <font name='Mono'>OptimizationResult</font> con "
        "questi campi principali:"),
      T([["Campo", "Significato"],
         ["x, x_dict", "soluzione (vettore, oppure dizionario nome → valore)"],
         ["fun", "valore della foresta nella soluzione"],
         ["lower_bound", "limite certificato del vero ottimo (superiore se sense=\"max\")"],
         ["gap, rel_gap", "distanza massima dall'ottimo vero, assoluta e relativa"],
         ["trees_at_optimum", "frazione di alberi che nella soluzione valgono il loro minimo ammissibile"],
         ["x_heuristic, fun_heuristic", "soluzione e valore prima del raffinamento"],
         ["candidates, candidate_values, candidate_kinds", "tutti i candidati valutati, con valore e tipo (center_inbag, "
          "center_group, sample, proj_F, proj_leaf, polish)"],
         ["anchors", "indici dei campioni ancora usati"],
         ["n_evaluations, timing", "valutazioni della foresta e tempi di ogni fase in secondi"],
         ["summary()", "riepilogo testuale"]], [52, 118]),
      L("Alcuni criteri pratici per interpretare il risultato:"),
      *B(["<b>Gap piccolo</b> rispetto alla precisione che interessa: la soluzione è di fatto ottima, non serve altro.",
          "<b>Gap grande</b>: non significa che la soluzione sia cattiva, perché il bound può essere largo. Il "
          "confronto utile è con l'<b>errore del modello</b> (errore out-of-bag o di validazione incrociata): se le "
          "differenze in gioco sono molto più piccole dell'errore di predizione, ottimizzare oltre non ha senso "
          "pratico, e conviene invece verificare sperimentalmente.",
          "<b>Obiettivo vicino a zero</b>: il gap relativo esplode (come nell'esempio della sezione 3); guardare "
          "quello assoluto.",
          "<b>trees_at_optimum</b> alto (oltre il 90 %) indica che quasi tutti gli alberi concordano: il bound è "
          "stretto e la soluzione affidabile.",
          "Per confronti con i risultati pubblicati usare <font name='Mono'>fun_heuristic</font> con le impostazioni "
          "della sezione 7."]),
      ]

# ------------------------------------------------------------------ 7
S += [P("7. Opzioni di solve()", h1),
      T([["Opzione", "Default", "Significato e quando cambiarla"],
         ["M", "10", "numero di campioni ancora accettati. 10 basta quasi sempre; aumentare (20–40) con molti vincoli"],
         ["n_proj", "10", "massimo numero di proiezioni su foglia ∩ F per campione"],
         ["eps", "regola dell'articolo", "raggio di compatibilità nella metrica normalizzata; aumentarlo accetta "
          "campioni più lontani da F"],
         ["anchor", "\"leaf\"", "\"leaf\": foglia ottima per albero (sezione 5.4); \"sample\": regola dell'articolo"],
         ["center", "\"analytic\"", "centro delle regioni: analitico oppure \"chebyshev\" (palla inscritta più grande)"],
         ["weights", "\"range\"", "metrica: 1/intervallo dei dati; None per la metrica euclidea dell'articolo; "
          "oppure un vettore di pesi"],
         ["polish", "True", "attiva il raffinamento; False lascia la sola euristica"],
         ["polish_starts", "3", "quanti candidati migliori raffinare"],
         ["polish_sweeps", "20", "massimo numero di passate sulle direzioni"],
         ["polish_random", "2·d", "direzioni casuali per passata"],
         ["certify", "True", "calcola lower bound e gap"],
         ["seed", "0", "seme casuale (ordine delle foglie e direzioni casuali): i risultati sono riproducibili"]],
        [30, 30, 110]),
      L("Per riprodurre il metodo dell'articolo:"),
      C('res = opt.solve(anchor="sample", polish=False, weights=None, M=4)'),
      P("Esiste anche la forma compatta "
        "<font name='Mono'>optimize_forest(rf, X, y, A_ub=A, b_ub=b, M=10)</font>, che accetta insieme le opzioni "
        "del costruttore e quelle di <font name='Mono'>solve()</font>."),
      ]

# ------------------------------------------------------------------ 8
S += [P("8. Prestazioni", h1),
      L("<b>Esempio Tripod dell'articolo</b> (100 foreste da 25 alberi, M = 4), confrontato con una griglia "
        "1000 × 1000. In tutti i 100 casi il lower bound è risultato non superiore all'ottimo della griglia."),
      T([["Caso", "Solo euristica: errore medio, bacini sbagliati", "Con raffinamento", "Gap certificato medio"],
         ["Solo limiti, anchor=\"sample\"", "4,1 %, 20 su 100 (articolo: 5,5 %, 22 su 100)", "0,09 %, 4 su 100", "20 %"],
         ["Solo limiti, anchor=\"leaf\"", "3,7 %, 18 su 100", "0,09 %, 5 su 100", "20 %"],
         ["Vincolo a triangolo", "0 %, 0 su 100", "0 %, 0 su 100", "1 %"]], [42, 58, 36, 34]),
      L("<b>Problema sintetico in 12 variabili</b> (1000 alberi, 1000 campioni), confrontato con differential "
        "evolution sulla stessa macchina a 2 core:"),
      T([["Caso", "rfopt", "Differential evolution"],
         ["Senza vincoli", "0,792 in 1,6 s", "0,793 in 35 s"],
         ["Con 3 vincoli lineari", "0,906 in 4,9 s", "0,909 in 33 s"]], [56, 57, 57]),
      L("<b>Effetto della dimensione delle foglie</b> (8 funzioni multimodali, 6 variabili, 300 alberi): errore "
        "dell'euristica senza raffinamento in % dell'intervallo del target, rispetto al miglior valore trovato da "
        "qualunque metodo; in ogni cella anchor=\"leaf\" / anchor=\"sample\"."),
      T([["min_samples_leaf", "1", "3", "5", "10"],
         ["Solo limiti", "0,64 / 0,64", "2,57 / 2,70", "2,20 / 2,42", "1,18 / 1,50"],
         ["2 vincoli lineari", "7,9 / 10,2", "4,9 / 7,3", "4,1 / 6,8", "3,1 / 5,6"]], [38, 33, 33, 33, 33]),
      P("Con i vincoli l'ancoraggio alla foglia richiede anche circa il 40 % di valutazioni in meno. Dopo il "
        "raffinamento le due varianti si equivalgono. Il gap certificato si riduce al crescere delle foglie: "
        "circa 16 % con foglie unitarie, 1,5 % con 10 campioni per foglia (senza vincoli)."),
      ]

# ------------------------------------------------------------------ 9
S += [P("9. Limiti e buone pratiche", h1),
      *B(["<b>Nessuna garanzia a priori di ottimo globale.</b> Il gap è l'unica misura certa della qualità; con "
          "foreste bootstrap è spesso pessimistico.",
          "<b>L'ottimo di un modello non è l'ottimo del processo.</b> La foresta è precisa solo dove ci sono dati: "
          "conviene verificare sperimentalmente la soluzione, e diffidare di soluzioni in zone con pochi campioni.",
          "<b>Modelli supportati:</b> RandomForestRegressor, ExtraTreesRegressor, liste di alberi di regressione, "
          "con una sola uscita. Il gradient boosting non è ancora supportato.",
          "<b>Variabili continue.</b> Per variabili intere si può arrotondare la soluzione e valutarla con "
          "<font name='Mono'>opt.predict(x)</font>; il supporto nativo non c'è ancora.",
          "<b>Dati di training nell'ordine originale</b>, altrimenti l'euristica degrada (con un avviso).",
          "<b>Modelli salvati con versioni vecchie di scikit-learn</b> (per esempio il bundle del Tripod, salvato "
          "con la 1.2) vanno caricati in un ambiente con quella versione; rfopt ricostruisce comunque i campioni "
          "bootstrap dai semi degli alberi.",
          "<b>Precisione numerica.</b> scikit-learn confronta le variabili in precisione singola con le soglie: "
          "rfopt replica lo stesso confronto, quindi i valori riportati coincidono con "
          "<font name='Mono'>model.predict</font>."]),
      ]

# ------------------------------------------------------------------ 10
S += [P("10. Riferimenti", h1),
      *B(["M. Leonesio, L. Fagiano, <i>A scalable, approximate optimization approach for random forests under "
          "polytopic constraints</i>, Information Sciences 746 (2026) 123435, doi:10.1016/j.ins.2026.123435.",
          "Codice dell'esempio accademico: Zenodo, doi:10.5281/zenodo.13753598.",
          "L. Breiman, <i>Random forests</i>, Machine Learning 45 (2001) 5–32.",
          "P. Geurts, D. Ernst, L. Wehenkel, <i>Extremely randomized trees</i>, Machine Learning 63 (2006) 3–42.",
          "V. V. Mišić, <i>Optimization of tree ensembles</i>, Operations Research 68 (2020) 1605–1624.",
          "S. Boyd, L. Vandenberghe, <i>Convex Optimization</i>, Cambridge University Press, 2004 (centro analitico, "
          "centro di Chebyshev)."]),
      ]

def glue(story):
    from reportlab.platypus import CondPageBreak
    W = 170 * mm

    def H(f):
        if isinstance(f, KeepTogether):
            return sum(H(c) for c in f._content)
        return f.wrap(W, 1e6)[1]
    out = []
    for i, f in enumerate(story):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2", "lead") and i + 1 < len(story):
            need = 0.0
            j = i
            while j < len(story) and isinstance(story[j], Paragraph) and story[j].style.name in ("h1", "h2", "lead"):
                need += H(story[j]) + 14; j += 1
            if f.style.name == "lead" or (j < len(story) and not isinstance(story[j], Paragraph)):
                if j < len(story):
                    need += min(H(story[j]), 110 * mm)
            else:
                need += 30 * mm
            if j == i + 1 or f.style.name != "h2" or not (i > 0 and isinstance(story[i - 1], Paragraph) and story[i - 1].style.name == "h1"):
                out.append(CondPageBreak(need))
        out.append(f)
    return out


S = glue(S)
doc = Doc(os.path.join(HERE, "..", "rfopt_manuale.pdf"), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
          topMargin=20 * mm, bottomMargin=22 * mm, title="rfopt – Manuale d'uso", author="Marco Leonesio",
          subject="Ottimizzazione di Random Forest con vincoli lineari")
fr = Frame(20 * mm, 22 * mm, 170 * mm, 255 * mm, id="f")
doc.addPageTemplates([PageTemplate("cover", [fr]), PageTemplate("main", [fr], onPage=footer)])
doc.multiBuild(S)
print("ok")
