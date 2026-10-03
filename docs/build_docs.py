"""Builds the Mapará PDF documentation (Portuguese)."""
from pathlib import Path

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image as RLImage, KeepTogether, ListFlowable,
                                ListItem, PageBreak, Paragraph, Preformatted,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

VERSION = "0.19.9"
HERE = Path(__file__).parent
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)

F = "/usr/share/fonts/truetype/liberation/LiberationSans-"
pdfmetrics.registerFont(TTFont("LS", F + "Regular.ttf"))
pdfmetrics.registerFont(TTFont("LS-B", F + "Bold.ttf"))
pdfmetrics.registerFont(TTFont("LS-I", F + "Italic.ttf"))
pdfmetrics.registerFont(TTFont("LS-BI", F + "BoldItalic.ttf"))
pdfmetrics.registerFontFamily("LS", normal="LS", bold="LS-B", italic="LS-I",
                              boldItalic="LS-BI")

NAVY = colors.HexColor("#1d3a57")
RED = colors.HexColor("#b3262d")
GREY = colors.HexColor("#f2f2ee")
NOTE = colors.HexColor("#eef4f8")
WARN = colors.HexColor("#fbf1e6")

S = {
    "title": ParagraphStyle("title", fontName="LS-B", fontSize=26, leading=31,
                            textColor=NAVY, alignment=TA_CENTER, spaceAfter=6),
    "subtitle": ParagraphStyle("sub", fontName="LS", fontSize=13, leading=17,
                               textColor=colors.HexColor("#555555"),
                               alignment=TA_CENTER, spaceAfter=4),
    "h1": ParagraphStyle("h1", fontName="LS-B", fontSize=16, leading=20,
                         textColor=NAVY, spaceBefore=14, spaceAfter=7,
                         keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName="LS-B", fontSize=12.5, leading=16,
                         textColor=NAVY, spaceBefore=10, spaceAfter=4,
                         keepWithNext=1),
    "h3": ParagraphStyle("h3", fontName="LS-B", fontSize=10.5, leading=14,
                         spaceBefore=6, spaceAfter=2),
    "p": ParagraphStyle("p", fontName="LS", fontSize=10, leading=14,
                        spaceAfter=5),
    "cell": ParagraphStyle("cell", fontName="LS", fontSize=9, leading=12),
    "cellb": ParagraphStyle("cellb", fontName="LS-B", fontSize=9, leading=12),
    "code": ParagraphStyle("code", fontName="Courier", fontSize=9, leading=12,
                           backColor=GREY, borderPadding=(5, 6, 5, 6),
                           leftIndent=6, rightIndent=6, spaceBefore=4,
                           spaceAfter=8),
    "caption": ParagraphStyle("cap", fontName="LS-I", fontSize=8.5, leading=11,
                              textColor=colors.HexColor("#555555"),
                              alignment=TA_CENTER, spaceAfter=8),
}


def P(t, st="p"):
    return Paragraph(t, S[st])


def H1(t):
    return P(t, "h1")


def H2(t):
    return P(t, "h2")


def H3(t):
    return P(t, "h3")


def code(t):
    return Preformatted(t, S["code"])


def bullets(items, numbered=False):
    return ListFlowable(
        [ListItem(P(i), leftIndent=14, value=None) for i in items],
        bulletType="1" if numbered else "bullet", start=1 if numbered else None,
        bulletFontName="LS", bulletFontSize=9.5,
        leftIndent=22 if numbered else 14,
        bulletDedent=18 if numbered else 8, spaceAfter=4)


def box(content, bg=NOTE, title=None):
    flow = []
    if title:
        flow.append(P(f"<b>{title}</b>"))
    flow += [P(c) if isinstance(c, str) else c for c in content]
    t = Table([[flow]], colWidths=[16.4 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#c9c9c0")),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return KeepTogether([t, Spacer(1, 8)])


def table(rows, widths, header=True):
    data = [[Paragraph(str(c), S["cellb" if (header and r == 0) else "cell"])
             for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9c9c0")),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e3e8ee")))
    t.setStyle(TableStyle(style))
    return KeepTogether([t, Spacer(1, 8)])


def footer(title):
    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont("LS", 8)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawString(2 * cm, 1.2 * cm, f"Mapará {VERSION} - {title}")
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"{doc.page}")
        canvas.restoreState()
    return draw


def glue(story):
    """Keep headings, and paragraphs ending with ':', with what follows."""
    out, i = [], 0
    while i < len(story):
        f = story[i]
        is_head = isinstance(f, Paragraph) and f.style.name in ("h1", "h2", "h3")
        is_lead = isinstance(f, Paragraph) and f.getPlainText().rstrip().endswith(":")
        if (is_head or is_lead) and i + 1 < len(story):
            group = [f]
            j = i + 1
            # a heading followed by a lead-in paragraph: keep all three together
            while j < len(story) and isinstance(story[j], Paragraph) and \
                    story[j].getPlainText().rstrip().endswith(":") and len(group) < 3:
                group.append(story[j])
                j += 1
            if j < len(story):
                group.append(story[j])
                j += 1
            flat = []
            for g in group:  # avoid KeepTogether inside KeepTogether
                flat += list(g._content) if isinstance(g, KeepTogether) else [g]
            out.append(KeepTogether(flat))
            i = j
        else:
            out.append(f)
            i += 1
    return out


def build(path, title, story):
    story = glue(story)
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2.3 * cm,
                            rightMargin=2.3 * cm, topMargin=2 * cm,
                            bottomMargin=2 * cm, title=f"Mapará - {title}",
                            author="Mapará")
    doc.build(story, onFirstPage=footer(title), onLaterPages=footer(title))


LOGO = HERE / "images" / "mapara_logo_dark.png"


def cover(sub1, sub2):
    out = [Spacer(1, 3.2 * cm)]
    if LOGO.exists():
        im = Image.open(LOGO)
        w = 9 * cm
        out += [RLImage(str(LOGO), width=w, height=w * im.height / im.width),
                Spacer(1, 0.8 * cm)]
    return out + [P("MAPARÁ", "title"),
                  P("mapas rápidos de distribuição de peixes",
                    "subtitle"), Spacer(1, 0.4 * cm), P(sub1, "subtitle"),
                  P(f"versão {VERSION}", "subtitle"), Spacer(1, 0.6 * cm),
                  P(sub2, "subtitle")]


# =========================================================== shared pieces
DATA_TABLE = [
    ["Dado", "Para quê", "Onde obter", "Obrigatório?"],
    ["<b>HydroRIVERS</b>", "Rios, com espessura proporcional ao tamanho",
     "Botão de download no programa (América do Sul: 95 MB)", "Recomendado"],
    ["<b>HydroBASINS</b>", "Destacar/escurecer a bacia dos pontos; bacia no mapa "
     "de localização", "Botão de download no programa (todos os níveis)",
     "Opcional"],
    ["<b>HydroLAKES</b>", "Lagos e represas detalhados",
     "Botão de download no programa (arquivo mundial, cerca de 800 MB)",
     "Opcional"],
    ["Relevo (Copernicus / ETOPO 2022)", "Relevo sombreado",
     "Baixado automaticamente e guardado em disco", "-"],
    ["Fronteiras (Natural Earth)", "Estados, países, mapa de localização, "
     "grandes lagos", "Baixado automaticamente", "-"],
]


def install_story(osname):
    mac = osname == "mac"
    st = cover(f"Guia de instalação para {'macOS' if mac else 'Windows'}",
               "Programa para mapas de distribuição em sistemática de peixes")
    st.append(PageBreak())

    st += [H1("Antes de começar"),
           P("O Mapará roda no seu próprio computador. Você usa o programa "
             "pelo navegador (Chrome, Safari, Firefox, Edge), mas <b>os seus "
             "arquivos de pontos são processados só no seu computador</b> e não "
             "são enviados a lugar nenhum (o programa usa a internet apenas para "
             "baixar camadas de dados e, se você pedir, nomes de rios): o "
             "endereço <b>localhost</b> significa "
             "\"este computador\"."),
           P("A instalação é feita <b>uma única vez</b> por computador e tem quatro "
             "etapas: instalar o Python, colocar a pasta do programa no lugar, "
             "instalar as bibliotecas e (opcionalmente) baixar os dados de rios, "
             "bacias e lagos."),
           table([["Você vai precisar de", ""],
                  ["Sistema", "macOS 11 ou mais recente" if mac else
                   "Windows 10 ou 11 (64 bits)"],
                  ["Internet", "Na instalação e na primeira vez que fizer o mapa "
                   "de uma região nova (download do relevo)"],
                  ["Espaço em disco", "Cerca de 2-3 GB (bibliotecas, dados "
                   "hidrográficos e relevo guardado em disco; mapas da América do "
                   "Sul inteira somam uns 400 MB de relevo ETOPO)"],
                  ["Permissão", "Poder instalar programas no computador"]],
                 [4.5, 11.9]),
           ]

    # ---- step 1
    st += [H1("1. Instalar o Python")]
    if mac:
        st += [bullets([
            "Acesse <b>python.org</b> → <i>Downloads</i> e clique no botão de "
            "download do Python 3 para macOS.",
            "Abra o arquivo baixado (<i>.pkg</i>) e siga o instalador com as "
            "opções padrão.",
            "Ao terminar, o Finder abre a pasta <b>Aplicativos → Python 3.x</b>. "
            "Dê duplo clique em <b>Install Certificates.command</b>. Uma janela do "
            "Terminal abre, trabalha alguns segundos e termina. <b>Não pule este "
            "passo</b>: sem ele os downloads automáticos falham.",
            "Para conferir: abra o <b>Terminal</b> (Cmd + Espaço, digite "
            "<i>Terminal</i>, Enter) e digite:",
        ], numbered=True), code("python3 --version"),
            P("Deve aparecer algo como <i>Python 3.13.x</i>.")]
    else:
        st += [bullets([
            "Acesse <b>python.org</b> → <i>Downloads</i> e baixe o instalador do "
            "Python 3 para Windows (<i>Windows installer 64-bit</i>).",
            "Abra o instalador. <b>Na primeira tela, marque a caixa \"Add "
            "python.exe to PATH\"</b> (fica na parte de baixo) e só depois clique "
            "em <b>Install Now</b>.",
            "Se aparecer no final a opção <i>Disable path length limit</i>, "
            "clique nela (recomendado).",
            "Para conferir: abra o <b>Prompt de Comando</b> (tecla Windows, digite "
            "<i>cmd</i>, Enter) e digite:",
        ], numbered=True), code("python --version"),
            P("Deve aparecer algo como <i>Python 3.13.x</i>."),
            box(["Se ao digitar <i>python</i> abrir a <b>Microsoft Store</b>, o "
                 "Python do python.org não foi instalado ou a caixa \"Add "
                 "python.exe to PATH\" não foi marcada. Rode o instalador de novo "
                 "e marque a caixa. Também é possível desligar o atalho da Store "
                 "em <i>Configurações → Aplicativos → Configurações avançadas de "
                 "aplicativos → Aliases de execução de aplicativo</i>."],
                bg=WARN, title="Atenção")]

    # ---- step 2
    st += [H1("2. Colocar a pasta do programa no lugar")]
    if mac:
        st += [bullets([
            "Dê duplo clique no arquivo <b>Mapara_mac.zip</b>; o Mac cria a "
            "pasta <b>Mapara</b>.",
            "Mova essa pasta para <b>Documentos</b> (ou outro local fixo). Evite "
            "deixá-la em Downloads ou na Área de Trabalho sincronizada com o iCloud.",
        ], numbered=True)]
    else:
        st += [bullets([
            "Clique com o botão direito em <b>Mapara_windows.zip</b> → "
            "<b>Extrair tudo...</b> → escolha <b>Documentos</b> → Extrair.",
            "Confira que existe a pasta <b>Documentos\\Mapara</b> com os "
            "arquivos dentro.",
        ], numbered=True),
            box(["<b>Não rode o programa de dentro do zip.</b> O Windows deixa "
                 "abrir um zip como se fosse uma pasta, mas os arquivos .bat não "
                 "funcionam assim. Sempre use <i>Extrair tudo</i> primeiro."],
                bg=WARN, title="Atenção")]
    st.append(P("Conteúdo da pasta:"))
    files = ([["Mapas.command", "Abre o programa (duplo clique)"],
              ["Instalar.command", "Instala as bibliotecas (uma vez)"]] if mac else
             [["Mapas.bat", "Abre o programa (duplo clique)"],
              ["Instalar.bat", "Instala as bibliotecas (uma vez)"]])
    files += [["app.py", "Inicia a interface do programa"],
              ["mapara (pasta)", "O código do programa: a interface e o motor que "
               "desenha os mapas"],
              ["relief_map.py", "Uso pela linha de comando (opcional)"],
              ["requirements.txt", "Lista das bibliotecas necessárias"],
              ["MANUAL_Mapara.pdf", "Documentação completa do programa"],
              [f"INSTALACAO_{'Mac' if mac else 'Windows'}.pdf", "Este guia"]]
    st.append(table([["Arquivo", "Função"]] + files, [5.5, 10.9]))

    # ---- step 3
    st += [H1("3. Instalar as bibliotecas")]
    if mac:
        st += [bullets([
            "Na pasta Mapara, <b>clique com o botão direito</b> em "
            "<b>Instalar.command</b> e escolha <b>Abrir</b>.",
            "O macOS avisa que o arquivo é de um desenvolvedor não identificado. "
            "Clique em <b>Abrir</b> de novo. (Isso só é pedido na primeira vez.)",
            "Uma janela do Terminal mostra o progresso por alguns minutos. Ao final "
            "aparece <i>Done</i>. Pressione Enter para fechar.",
        ], numbered=True),
            box(["Se o macOS não oferecer o botão Abrir: vá em <i>Ajustes do "
                 "Sistema → Privacidade e Segurança</i>, role até o aviso sobre "
                 "<i>Instalar.command</i> e clique em <b>Abrir Mesmo Assim</b>."],
                title="Se o Mac bloquear o arquivo"),
            P("Alternativa manual (no Terminal):"),
            code("cd ~/Documents/Mapara\npython3 -m pip install -r requirements.txt")]
    else:
        st += [bullets([
            "Na pasta Mapara, dê duplo clique em <b>Instalar.bat</b>.",
            "Se aparecer <i>\"O Windows protegeu o computador\"</i> (SmartScreen), "
            "clique em <b>Mais informações</b> → <b>Executar assim mesmo</b>.",
            "Uma janela preta mostra o progresso por alguns minutos. Ao final "
            "aparece <i>Done</i>. Pressione uma tecla para fechar.",
        ], numbered=True),
            P("Alternativa manual (no Prompt de Comando):"),
            code("cd %USERPROFILE%\\Documents\\Mapara\n"
                 "py -3 -m pip install -r requirements.txt")]

    # ---- step 4
    st += [H1("4. Dados de rios, bacias e lagos (opcional, recomendado)"),
           P("O relevo e as fronteiras são baixados automaticamente. Os dados "
             "hidrográficos do HydroSHEDS (rios, bacias e lagos detalhados) são "
             "baixados <b>de dentro do programa</b>, uma única vez, quando você "
             "quiser:"),
           table(DATA_TABLE, [3.0, 4.0, 6.3, 3.1]),
           P("No programa, abra a aba <b>2 · Map</b> → <b>Data folder</b>. Para "
             "cada dado aparece se ele já está no computador ou um botão "
             "<b>Download</b> com o tamanho do arquivo; a região (América do Sul "
             "por padrão) é escolhida conforme a área do mapa e pode ser trocada. "
             "O download corre em segundo plano (o programa continua utilizável) "
             "e uma barra mostra o andamento, a velocidade e o tempo restante; se "
             "for interrompido, o próximo download continua de onde parou. Depois "
             "o arquivo é descompactado e preparado para leitura rápida, também "
             "com barra de progresso (para os rios da América do Sul, alguns "
             "minutos, só na primeira vez). Os dados são gratuitos para "
             "uso científico, educacional e comercial, com atribuição; ao "
             "baixá-los você concorda com a licença do HydroSHEDS."),
           P("Se um dado estiver ligado mas ainda não tiver sido baixado, o mapa "
             "é desenhado sem ele, com um aviso. Se a rede da sua instituição "
             "bloquear o download, baixe os arquivos à mão em "
             "<b>hydrosheds.org</b> (HydroRIVERS, HydroBASINS standard, "
             "HydroLAKES, formato <i>shapefile</i>), descompacte e coloque as "
             "pastas dentro da pasta Mapara: o programa os encontra sozinho. "
             "Também é possível deixar o arquivo zipado na pasta Mapara e clicar em "
             "<i>Install</i>, em 2 · Map → Data folder."),
           P("Se você já usa o programa em outro computador, pode simplesmente "
             "copiar essas pastas de lá, e também a pasta oculta "
             "<i>.relief_cache</i>, que guarda o relevo já baixado.")]

    # ---- step 5
    st += [H1("5. Abrir e fechar o programa")]
    if mac:
        st += [bullets([
            "Na primeira vez: botão direito em <b>Mapas.command</b> → <b>Abrir</b> "
            "→ <b>Abrir</b>. Nas próximas, basta um duplo clique.",
            "Abre uma janela do Terminal. <b>Deixe-a aberta</b>: é ela que mantém "
            "o programa funcionando.",
            "Alguns segundos depois o navegador abre o endereço "
            "<b>http://localhost:8501</b> com o programa.",
            "Para <b>fechar</b>: feche a janela do Terminal (confirme "
            "<i>Encerrar</i> se o Mac perguntar).",
        ], numbered=True)]
    else:
        st += [bullets([
            "Dê duplo clique em <b>Mapas.bat</b> (se o SmartScreen aparecer: "
            "<i>Mais informações → Executar assim mesmo</i>).",
            "Abre uma janela preta. <b>Deixe-a aberta</b>: é ela que mantém o "
            "programa funcionando.",
            "Na primeira vez o <b>Firewall do Windows</b> pode perguntar se o "
            "Python pode acessar a rede. Tanto <i>Permitir</i> quanto "
            "<i>Cancelar</i> funcionam: o programa só conversa com o próprio "
            "computador.",
            "Alguns segundos depois o navegador abre <b>http://localhost:8501</b> "
            "com o programa.",
            "Para <b>fechar</b>: feche a janela preta.",
        ], numbered=True),
            P("Dica: clique com o botão direito em Mapas.bat → <i>Enviar para → "
              "Área de trabalho (criar atalho)</i> para ter um atalho à mão.")]
    st.append(box([
        "Se o navegador mostrar <i>\"localhost refused to connect\"</i> "
        "(ERR_CONNECTION_REFUSED), o navegador abriu antes de o programa terminar "
        "de iniciar. Espere 20-30 segundos e recarregue a página. Se continuar, "
        "leia a mensagem na janela " + ("do Terminal." if mac else "preta.")],
        title="\"Não é possível acessar esse site\""))

    # ---- step 6
    st += [H1("6. Atualizar para uma nova versão"),
           bullets(["Feche o programa (feche a janela " +
                    ("do Terminal" if mac else "preta") + ").",
                    "Copie <b>todo o conteúdo</b> da nova pasta Mapara (inclusive "
                    "a pasta <b>mapara</b>) por cima da antiga, escolhendo "
                    "<b>Substituir</b>.",
                    "Se a nova versão pedir bibliotecas novas, rode " +
                    ("Instalar.command" if mac else "Instalar.bat") + " de novo.",
                    "Abra o programa. A versão aparece abaixo do nome, no alto da "
                    "barra lateral."], numbered=True),
           P("Seus estilos, arquivos de pontos e figuras ficam na pasta e não são "
             "apagados na atualização. A partir da 0.19, os dados de rios e lagos "
             "que o próprio Mapará baixou (pasta <i>hydrosheds</i>) são guardados "
             "numa cópia compacta: na primeira abertura, os arquivos completos "
             "baixados pelo programa são substituídos por essa cópia, depois de "
             "ela ser conferida; os lagos ficam só para as regiões dos seus rios e "
             "bacias. Arquivos que você mesmo colocou fora da pasta "
             "<i>hydrosheds</i> são lidos, nunca apagados.")]

    # ---- troubleshooting
    st += [H1("7. Problemas comuns")]
    if mac:
        rows = [["Mensagem ou sintoma", "Solução"],
                ["<i>command not found: python3</i>",
                 "O Python não está instalado. Veja o passo 1."],
                ["<i>No module named streamlit</i> (ou rasterio, pyogrio...)",
                 "As bibliotecas não estão instaladas no Python que o Mapará usa. "
                 "Rode Instalar.command (passo 3). Com mais de um Python instalado, "
                 "Instalar.command e Mapas.command escolhem a mesma versão testada "
                 "(3.13 ou 3.12, se houver) e mostram qual estão usando."],
                ["<i>CERTIFICATE_VERIFY_FAILED</i>",
                 "Falta o passo de certificados: Aplicativos → Python 3.x → "
                 "Install Certificates.command."],
                ["\"não pode ser aberto porque é de um desenvolvedor não "
                 "identificado\"", "Botão direito → Abrir → Abrir, ou Ajustes → "
                 "Privacidade e Segurança → Abrir Mesmo Assim."],
                ["<i>Permission denied</i> ao abrir Mapas.command",
                 "No Terminal: <font name='Courier'>cd ~/Documents/Mapara"
                 "</font> e depois <font name='Courier'>chmod +x *.command</font>"],
                ["localhost refused to connect",
                 "Espere e recarregue; se persistir, leia a janela do Terminal."],
                ["Erros ao baixar relevo ou fronteiras numa rede institucional",
                 "A rede pode bloquear downloads ou exigir proxy. Teste em outra "
                 "rede ou peça liberação à TI."],
                ["Uma camada não aparece (rios, bacias, lagos)",
                 "Veja a seção <i>Data folder</i> no programa: <i>MISSING</i> indica "
                 "arquivo não encontrado."]]
    else:
        rows = [["Mensagem ou sintoma", "Solução"],
                ["<i>Python was not found</i> ou abre a Microsoft Store",
                 "Instale o Python do python.org marcando \"Add python.exe to "
                 "PATH\" (passo 1)."],
                ["<i>No module named streamlit</i> (ou rasterio, pyogrio...)",
                 "Rode Instalar.bat (passo 3)."],
                ["O Instalar.bat falha ao instalar <i>rasterio</i> ou "
                 "<i>pyogrio</i> (\"building wheel\", \"GDAL\")",
                 "A versão do Python é nova demais para essas bibliotecas. Não é "
                 "preciso desinstalar o Python que já existe: instale também a "
                 "versão 3.13 do python.org (as duas podem conviver) e rode "
                 "Instalar.bat de novo. Instalar.bat e Mapas.bat escolhem "
                 "sozinhos a mesma versão testada (3.13 ou 3.12) quando ela "
                 "existe, e mostram qual estão usando."],
                ["\"O Windows protegeu o computador\"",
                 "Mais informações → Executar assim mesmo."],
                ["O antivírus bloqueia o .bat",
                 "Peça à TI para liberar a pasta Mapara, ou rode os comandos "
                 "manualmente (passo 3)."],
                ["A janela preta abre e fecha imediatamente",
                 "Abra o Prompt de Comando, vá até a pasta (<font name='Courier'>"
                 "cd %USERPROFILE%\\Documents\\Mapara</font>) e digite "
                 "<font name='Courier'>Mapas.bat</font> para ver a mensagem."],
                ["localhost refused to connect",
                 "Espere e recarregue; se persistir, leia a janela preta."],
                ["Erros ao baixar relevo ou fronteiras numa rede institucional",
                 "A rede pode bloquear downloads ou exigir proxy. Teste em outra "
                 "rede ou peça liberação à TI."],
                ["Uma camada não aparece (rios, bacias, lagos)",
                 "Veja a seção <i>Data folder</i> no programa: <i>MISSING</i> indica "
                 "arquivo não encontrado."]]
    st.append(table(rows, [6.4, 10.0]))
    st.append(P("Ao pedir ajuda, copie o texto completo da janela " +
                ("do Terminal" if mac else "preta") +
                " ou do painel <i>Details</i> do programa: a mensagem de erro "
                "quase sempre indica a causa."))
    return st


# =========================================================== manual
def manual_story():
    st = cover("Manual do programa",
               "Mapas de distribuição prontos para publicação, com relevo, "
               "hidrografia, bacias e localidades-tipo")
    st.append(PageBreak())

    st += [H1("Sumário"),
           bullets(["O que é o Mapará", "Visão geral: o que ele faz",
                    "Arquivos de pontos e agrupamento",
                    "A interface", "A tabela de pontos",
                    "Prévia e exportação", "Estilos e memória",
                    "Dados utilizados e como citá-los", "Como citar o Mapará",
                    "Limitações conhecidas",
                    "Uso pela linha de comando (avançado)",
                    "Pastas e arquivos do programa", "Histórico de versões"],
                   numbered=True),
           PageBreak()]

    # 1
    st += [H1("1. O que é o Mapará"),
           P("O Mapará é um programa para produzir mapas de distribuição "
             "para trabalhos de sistemática e taxonomia de peixes, sem precisar de "
             "QGIS ou R. Você fornece os pontos de ocorrência (KML do Google Earth "
             "ou planilha CSV), escolhe as camadas com alguns cliques e exporta "
             "uma figura em alta resolução."),
           P("O programa roda localmente: a interface abre no navegador, mas "
             "seus dados não saem do computador. Ele baixa da internet apenas o "
             "relevo e as fronteiras, conforme a necessidade, e guarda tudo em "
             "cache para as próximas vezes.")]
    img = HERE / "images" / "example_map.jpg"
    if img.exists():
        im = Image.open(img)
        im.thumbnail((1100, 2200))
        small = OUT / "example.jpg"
        im.convert("RGB").save(small, quality=85)
        w = 8.5 * cm
        h = w * im.height / im.width
        st += [RLImage(str(small), width=w, height=h),
               P("Exemplo: relevo com a paleta regional, rede de rios HydroRIVERS "
                 "com espessura proporcional à área de drenagem, represa "
                 "preenchida, divisas estaduais, localidade-tipo (estrela), escala, "
                 "norte e mapa de localização com a bacia destacada.", "caption")]

    # 2
    st += [H1("2. Visão geral: o que ele faz"),
           table([["Recurso", "Descrição"],
                  ["Relevo sombreado", "Pode ser desligado para um mapa plano. "
                   "Copernicus 90 m para mapas regionais e "
                   "ETOPO 2022 (com fundo oceânico) para mapas grandes, escolhidos "
                   "automaticamente. Cores hipsométricas com sombreamento. "
                   "Paletas: <i>regional</i> (vales verdes, planaltos castanhos), "
                   "<i>pale</i> (mais clara) e <i>continental</i> (com fundo "
                   "oceânico e picos brancos). Controle de quanto o verde sobe nas "
                   "encostas e da intensidade do relevo."],
                  ["Rios", "HydroRIVERS, com espessura proporcional à área de "
                   "drenagem e densidade ajustável (só os grandes rios ou muitos "
                   "tributários)."],
                  ["Lagos e represas", "Preenchidos: só os grandes (Natural Earth) "
                   "ou detalhados (HydroLAKES)."],
                  ["Litoral e fronteiras", "Linha de costa (liga/desliga, cor e "
                   "espessura) e divisas de estados, países ou ambos."],
                  ["Pontos", "Cada arquivo é um táxon, com nome, cor, símbolo e "
                   "tamanho próprios; estrela na "
                   "localidade-tipo, legenda automática com nomes em itálico "
                   "(sp., cf., aff. ficam em redondo)."],
                  ["Nomes dos pontos", "Opcionais (todos ou só localidades-tipo), "
                   "com afastamento automático de nomes sobrepostos e linhas de "
                   "chamada."],
                  ["Bacia dos pontos", "Com o HydroBASINS: destaca a(s) bacia(s) "
                   "que contêm os pontos no mapa de localização, escurece o mapa "
                   "fora dela(s) e/ou desenha seu contorno."],
                  ["Moldura", "Coordenadas em graus e minutos (48°00′W) ou só "
                   "graus (48°W), lados escolhidos, rótulos verticais, grade "
                   "configurável (cor, espessura, estilo, opacidade)."],
                  ["Elementos de canto", "Mapa de localização, legenda, escala e "
                   "norte, colocados automaticamente nos cantos que cobrem menos "
                   "pontos (ou onde você mandar)."],
                  ["Tabela de pontos", "Incluir/excluir pontos e mudar a "
                   "localidade-tipo sem alterar o arquivo original."],
                  ["Exportação", "PNG, TIFF, PDF ou SVG, a 300, 600 ou 1200 dpi, "
                   "com largura em cm."],
                  ["Estilos", "Salvar, carregar, apagar e restaurar o padrão; o "
                   "programa também reabre como você o deixou."]],
                 [3.6, 12.8])]

    # 3
    st += [H1("3. Arquivos de pontos e agrupamento"),
           H2("KML e KMZ (Google Earth)"),
           P("Todos os marcadores (<i>placemarks</i>) do arquivo são lidos, em "
             "qualquer pasta. O <b>nome</b> do marcador é o texto que pode aparecer "
             "no mapa ao lado do ponto (por exemplo, o número de catálogo). Se o "
             "KML tiver campos de dados, eles podem ser usados como gênero, espécie, "
             "status de tipo etc., igual às colunas de um CSV. São lidos os campos "
             "do padrão KML (<i>ExtendedData</i>, como os do Google My Maps) e "
             "também os escritos na <b>descrição</b> do marcador, em linhas "
             "\"Campo: valor\" (por exemplo, <i>Taxon: Awaous tajasica</i> ou "
             "<i>Type status: Holotype</i>, como no portal da coleção do MNRJ) ou "
             "numa tabela HTML (exportações do Google Earth, GBIF e outros). O nome "
             "da pasta de cada marcador também pode servir de nome do táxon."),
           H2("CSV (planilha)"),
           P("Salve a planilha como CSV (separado por vírgula, ponto e vírgula ou "
             "tabulação; o Excel em português usa ponto e vírgula e funciona). "
             "O programa reconhece estas colunas (maiúsculas e acentos não "
             "importam), inclusive os nomes do padrão Darwin Core usados pelo GBIF "
             "e pelo speciesLink:"),
           table([["Papel", "Nomes reconhecidos", "Conteúdo"],
                  ["Longitude <b>(obrigatória)</b>",
                   "longitude, lon, long, lng, decimalLongitude",
                   "Graus decimais (-47.58 ou -47,58) ou graus-minutos-segundos "
                   "(47°34'48\"W, 47 34 48 W, 47°34.8'W)"],
                  ["Latitude <b>(obrigatória)</b>", "latitude, lat, decimalLatitude",
                   "Idem (7°26'S, -7.4333...)"],
                  ["Gênero", "genus, gênero", "Só o gênero"],
                  ["Espécie", "species, espécie, specificEpithet, scientificName, "
                   "taxon", "O nome completo (<i>Eleusis andina</i>) ou só o "
                   "epíteto (<i>andina</i>); o programa percebe qual dos dois"],
                  ["Tipo", "type, typeStatus, status, tipo",
                   "Escreva por exemplo <i>holotype</i> ou <i>holótipo</i>"],
                  ["Nome do ponto", "name, label, locality, localidade, voucher, "
                   "catalogNumber, tombo, lote",
                   "Texto que pode aparecer ao lado do ponto"]],
                 [3.4, 5.2, 7.8]),
           P("Coordenadas com S, W ou O (oeste) são negativas. Linhas com "
             "coordenadas ilegíveis são puladas, com aviso."),
           H2("O painel \"Columns\" de cada arquivo"),
           P("Para cada arquivo adicionado, a aba 1 · Points mostra um painel "
             "<i>Columns</i> com o que o programa entendeu: qual coluna é a "
             "longitude, a latitude, o gênero, a espécie (e se ela traz o nome "
             "completo ou só o epíteto), o tipo e o nome do ponto. Se o programa "
             "errar, basta escolher outra coluna no menu. <b>O arquivo original "
             "não é alterado.</b> Abaixo de cada arquivo aparece um resumo do que "
             "foi lido (por exemplo, \"3 genera, 9 species - e.g. Eleusis "
             "andina…\"); se nenhum nome de espécie for lido, aparece um aviso."),
           H2("Agrupar por arquivo, gênero ou espécie"),
           P("Em <i>Grouping → Group points by</i>:"),
           bullets(["<b>file</b> (padrão): cada arquivo é um táxon, com nome, cor, "
                    "símbolo e tamanho próprios, mesmo que dois arquivos tenham o "
                    "mesmo nome.",
                    "<b>genus</b>: os pontos de todos os arquivos são agrupados pelo "
                    "gênero; um mapa de distribuição dos gêneros.",
                    "<b>species</b>: agrupados pelo nome completo da espécie. Se o "
                    "arquivo tiver o gênero numa coluna e o epíteto noutra, o nome "
                    "completo é montado automaticamente. Pontos com gênero mas sem "
                    "espécie aparecem como <i>Gênero</i> sp."]),
           P("<i>Show only these genera</i> e <i>Show only these species</i> "
             "limitam o que aparece no mapa (vazio = todos). Exemplos:"),
           table([["Mapa desejado", "Group by", "Show only"],
                  ["Distribuição dos gêneros", "genus", "(vazio)"],
                  ["Espécies de um só gênero", "species", "o gênero, ex. Eleusis"],
                  ["Todas as espécies", "species", "(vazio)"],
                  ["Algumas espécies escolhidas", "species", "as espécies"]],
                 [6, 3.2, 7.2]),
           P("A legenda, as cores e os símbolos acompanham sempre o agrupamento. "
             "No modo <i>species</i>, a opção <b>Colour by genus, symbol by "
             "species</b> dá uma cor a cada gênero e um símbolo diferente a cada "
             "uma de suas espécies."),
           H2("Nomes na legenda"),
           P("Em 3 · Layout → Legend, <i>Species names</i> (no modo species):"),
           bullets(["<b>full names</b>: <i>Eleusis andina</i>, <i>Xanthopygus "
                    "orinocensis</i>;",
                    "<b>abbreviated genus if only one</b>: <i>E. andina</i>, <i>E. "
                    "chapadensis</i> quando um só gênero está no mapa;",
                    "<b>epithets under genus headings</b>: o gênero como título (ou "
                    "como cabeçalho, se houver vários) e só os epítetos abaixo."]),
           P("O nome de cada táxon na legenda também pode ser digitado no seu "
             "cartão. Enquanto você não digitar, ele segue o formato escolhido. "
             "Gênero e espécie ficam em itálico; sp., cf., aff. e n. em redondo."),
           H2("Cores ligadas ao nome"),
           P("Por padrão, a aparência segue a posição no mapa atual: o 1º táxon é "
             "um círculo vermelho, o 2º um quadrado azul, e assim por diante (com "
             "muitos táxons, depois das 8 primeiras cores os símbolos mudam, para "
             "que dois táxons nunca fiquem iguais). Quando você <b>escolhe</b> a "
             "cor, o símbolo ou o tamanho de um táxon, a escolha fica ligada ao "
             "<b>nome</b>: <i>Eleusis andina</i> mantém essa aparência em todas as "
             "figuras, seja qual for o filtro. As escolhas ficam salvas nos "
             "estilos; <i>Reset</i> as apaga e volta ao padrão."),
           H2("Quem ganha a estrela (localidade-tipo)"),
           P("Um ponto recebe estrela quando o seu nome, a sua pasta no KML ou a "
             "coluna <i>type</i> do CSV contém: <b>holotype / holótipo</b>, "
             "<b>lectotype / lectótipo</b>, <b>neotype / neótipo</b>, "
             "<b>syntype / síntipo</b>, <b>type locality / localidade-tipo</b>, "
             "<b>loc. tipo</b>, ou só <b>type</b> / <b>tipo</b>. <b>Parátipos, "
             "paralectótipos e topótipos não ganham estrela</b>, nem textos como "
             "<i>not holotype</i>. A estrela pode ser mudada à mão na tabela de "
             "pontos."),
           P("A estrela é uma escolha de desenho, não um status do exemplar: a "
             "tabela de pontos mostra o <i>Type status</i> exatamente como está no "
             "arquivo, e a cópia exportada dos pontos traz esse status sem "
             "alteração, com a estrela numa coluna à parte (sim/não). O programa "
             "nunca escreve \"holótipo\" onde o arquivo não diz isso."),
           P("Ao abrir de novo um CSV exportado, a coluna <i>Type locality (star)</i> "
             "é respeitada: <b>yes/sim</b> põe a estrela e <b>no/não</b> a tira, "
             "mesmo contra o status; uma célula vazia significa que não houve "
             "escolha, e então o status decide; qualquer outro valor é apontado "
             "nos avisos e o status decide. Sem essa coluna, a estrela vem do "
             "status."),
           H2("Coordenadas que não são usadas"),
           P("Uma coordenada só é aceita se puder ser lida sem dúvida. São "
             "recusadas, por exemplo: minutos ou segundos de 60 ou mais "
             "(47 90 W), a letra de hemisfério do outro eixo (W numa latitude), "
             "sinal e letra contraditórios (-47 E), números a mais, e valores fora "
             "de ±90° / ±180°. O sinal de menos tipográfico (−) é entendido. As "
             "linhas recusadas aparecem nos avisos sob o mapa, com o número da "
             "linha e o motivo; corrija-as no arquivo e abra-o de novo.")]

    # 4
    st += [H1("4. A interface"),
           P("A tela tem duas partes. À esquerda, a <b>barra lateral</b> com todos os "
             "controles, organizada em três abas na ordem em que uma figura é "
             "montada. À direita, a <b>área principal</b>, com três abas: a "
             "prévia do mapa, a tabela de pontos e a exportação. Os nomes dos "
             "controles estão em inglês; passe o mouse sobre o <b>?</b> ao lado de "
             "um controle para ver uma ajuda curta."),
           P("Cada seção da barra lateral mostra no título o que está ligado (por "
             "exemplo, <i>Water · rivers on · lakes off</i>), para que se veja o "
             "estado do mapa sem abrir tudo. Todas as linhas do mapa (rios, litoral, "
             "países, estados, grade) usam a mesma fileira de controles: "
             "<b>cor · estilo de linha · espessura</b>."),
           H2("Primeira tela"),
           P("Sem arquivos abertos, a área principal mostra os três passos (pontos, "
             "mapa, exportação) e o botão <b>Try with example data</b>, que abre "
             "registros de exemplo de <i>Thayeria tapajonica</i> para ver um mapa "
             "pronto em segundos. O manual também pode ser aberto dali."),
           H2("Projetos: salvar e reabrir um mapa"),
           P("Logo abaixo do título, <b>Save project</b> guarda o mapa inteiro num "
             "único arquivo <b>.mapara</b>: os arquivos de pontos (o próprio "
             "conteúdo, não só o nome), as edições da tabela de pontos (pontos "
             "excluídos, estrelas, nomes), a escolha de colunas, o agrupamento e os "
             "filtros, nomes, cores e símbolos dos táxons, a área do mapa, todas as "
             "configurações e os nomes de rios. <b>Open project</b> reabre o "
             "arquivo e devolve a mesma figura (desde que as camadas de fundo - "
             "relevo, rios, bacias, lagos, água aberta - estejam disponíveis "
             "neste computador, e que um arquivo de relevo próprio, se usado, "
             "seja indicado de novo) - útil quando um revisor "
             "pede uma mudança meses depois, ou para mandar a figura a um colega. "
             "Caminhos do seu computador (pasta de dados, arquivo de relevo "
             "próprio) não entram no projeto, e um arquivo de pontos de mesmo nome "
             "mas conteúdo diferente nunca é substituído: o do projeto recebe o "
             "sufixo \"(project)\" (ou \"(project 2)\" e assim por diante). "
             "Um projeto salvo com quaisquer escolhas feitas nos controles abre "
             "de novo; um arquivo de projeto danificado, ou com valores que os "
             "controles não produzem, é recusado sem gravar nada."),
           P("Abrir um projeto <b>substitui</b> o mapa aberto: nada do mapa anterior "
             "(arquivos, cores, nomes, camadas) passa para o projeto. Só ficam as "
             "preferências do seu computador, como a pasta de dados. Se o projeto "
             "usava um arquivo de relevo próprio, ele é identificado pelo nome e "
             "por uma impressão digital (SHA-256); enquanto o mesmo arquivo não for "
             "indicado neste computador, o mapa é desenhado <b>sem relevo</b> e um "
             "aviso diz qual arquivo falta - o programa nunca troca o relevo sem "
             "avisar. O botão <i>Use the built-in relief instead</i> passa a usar o "
             "relevo do próprio Mapará."),
           P("Diferença entre estilo e projeto: um <b>estilo</b> guarda só a "
             "aparência (cores, camadas, moldura) para usar em outros mapas; um "
             "<b>projeto</b> guarda um mapa específico, com seus dados."),
           H2("Estilos e ajustes avançados (acima das abas)"),
           P("A lista de estilos traz primeiro três estilos prontos (<i>Colour "
             "relief</i>, <i>Plain map</i> e <i>Greyscale for print</i>, este com "
             "relevo cinza e símbolos em tons de cinza para impressão em preto e "
             "branco) e depois os seus. Abaixo, três botões: <b>Save</b> (salvar a "
             "aparência atual com um nome), <b>Reset</b> (voltar ao padrão; "
             "arquivos, nomes e área são mantidos) e <b>Delete</b> (apagar um "
             "estilo seu; os prontos não podem ser apagados)."),
           P("O botão <b>Advanced settings</b> mostra os ajustes raramente "
             "necessários: fonte do relevo, arquivo de relevo próprio, intensidade "
             "do sombreamento, opacidades, qualidade máxima e a pasta de dados. "
             "Escondidos, eles mantêm o valor escolhido."),
           P("Avisos (linhas puladas, dados que faltam, pontos com problemas) não "
             "aparecem mais espalhados: ficam reunidos numa caixa <b>notice(s)</b> "
             "logo abaixo do mapa."),
           H2("Aba 1 · Points"),
           P("Cada seção abre e fecha e mostra no título o que contém (por "
             "exemplo, <i>Files · 2 file(s), 83 points</i>)."),
           bullets(["<b>Files</b>: adicionar arquivos KML, KMZ ou CSV, ou reaproveitar "
                    "arquivos já usados (nada é selecionado automaticamente). Cada "
                    "arquivo aparece numa linha com o que foi lido (pontos, "
                    "localidades-tipo, gêneros e espécies); o botão <i>Columns</i> "
                    "abre as escolhas de colunas (seção 3).",
                    "<b>Grouping</b>: agrupar por arquivo, gênero ou espécie; "
                    "filtros <i>Show only</i>; cor por gênero e símbolo por "
                    "espécie (seção 3).",
                    "<b>Cores dos táxons</b>: clicar no quadrado de cor de um táxon "
                    "abre um painel com as cores da paleta e as <i>usadas "
                    "recentemente</i> (as últimas 8 escolhidas para táxons, lembradas "
                    "de uma sessão para outra) - um clique aplica a cor, sem precisar "
                    "anotar códigos -, e a escolha livre (<i>Custom colour</i>).",
                    "<b>Taxa</b>: uma linha por táxon com a cor, o símbolo (mostrado "
                    "pela própria forma), o tamanho e o nome na legenda, que "
                    "se edita clicando nele. Com muitos táxons, os seis primeiros "
                    "aparecem e <i>Show all</i> mostra os demais. Abaixo, as cores "
                    "padrão: <i>colour-blind safe</i> (seguras para daltônicos) ou "
                    "<i>greys</i> (tons de cinza para impressão); <i>Use for all</i> "
                    "devolve as cores padrão a todos os táxons.",
                    "<b>Type locality (star)</b>: o texto da estrela na legenda, por "
                    "exemplo <i>Localidade-tipo</i> ou <i>Holotype</i>, e o tamanho "
                    "da estrela em relação ao símbolo do táxon (padrão 2,2×, porque "
                    "a estrela ocupa menos área que um símbolo cheio).",
                    "<b>Point names</b>: nenhum, todos ou só localidades-tipo; tamanho "
                    "do texto; afastamento automático de nomes sobrepostos com linhas "
                    "de chamada."]),
           H2("Aba 2 · Map"),
           bullets(["<b>Area</b>: enquadramento automático com margem, ou Oeste, Leste, "
                    "Sul e Norte em graus decimais (negativos para W e S). Ao desligar "
                    "o automático, os campos começam com a vista atual.",
                    "<b>Relief</b>: <i>Show relief</i> liga/desliga o relevo. "
                    "Desligado, o mapa fica plano, só com o contorno dos continentes "
                    "(terra e mar em cores escolhidas), rios, lagos e fronteiras; é "
                    "mais rápido e não baixa relevo. Ligado: paleta (regional, pale, "
                    "continental); "
                    "<i>Lowland green extent</i> (quanto o verde sobe nas encostas); "
                    "<i>Hillshade strength</i>; <i>Elevation data</i>: auto, "
                    "Copernicus (90 m, só continente) ou ETOPO 2022 (~450 m, com fundo "
                    "oceânico). No modo auto o ETOPO só é usado quando um pixel da "
                    "figura exportada já é maior que a célula do ETOPO, de modo que "
                    "nenhum detalhe se perde. Opcionalmente, um GeoTIFF próprio.",
                    "<b>Water</b>: rios (HydroRIVERS) com <i>River detail</i> (de "
                    "poucos rios grandes a muitos tributários), cor, opacidade e "
                    "espessuras mínima e máxima; lagos e represas (nenhum, só grandes "
                    "pelo Natural Earth, ou detalhados pelo HydroLAKES) e sua cor.",
                    "<b>Lakes and water surfaces</b> (em <i>Water</i>; o <b>?</b> ao "
                    "lado explica cada opção): <i>none</i>; <i>large lakes</i> (Natural "
                    "Earth, só os grandes lagos, sem download - bom para mapas "
                    "continentais); <i>detailed lakes</i> (HydroLAKES, lagos e represas "
                    "a partir de 10 ha, um arquivo mundial de ~780 MB); <i>open "
                    "water</i> (JRC Global Surface Water, feito com imagens de 30 m e "
                    "guardado a ~110 m; em cada célula o programa registra a parte "
                    "que é água pelo tempo escolhido, de modo que canais estreitos "
                    "permanentes não desaparecem; é a água observada entre 1984 e "
                    "2021, não um levantamento atual de cada habitat): toda a superfície de "
                    "água, inclusive rios largos, rias como o baixo Tapajós e lagos de "
                    "várzea, com a escolha de quanto tempo a água precisa estar "
                    "presente (25% inclui a várzea sazonal, 50% é o padrão, 75% só a "
                    "quase permanente). Só uma opção é desenhada por vez, porque a "
                    "água aberta já contém os lagos. A água aberta vem em blocos de "
                    "10° × 10° (10-60 MB na Amazônia), baixados uma vez com o botão que "
                    "aparece ali; <b>mapas que a usam devem citar 'Source: EC "
                    "JRC/Google'</b> (lembrete na aba Export). A água aberta é "
                    "desenhada só sobre a terra: o mar junto à costa, que os dados "
                    "do JRC também contêm, fica com a cor do mar, e baías aparecem "
                    "como mar; lagoas costeiras separadas do mar permanecem (lagoas "
                    "ligadas ao mar por canais podem ser tratadas como mar perto da "
                    "costa). Com relevo Copernicus, a "
                    "separação entre terra e mar vem do próprio relevo (30-90 m), e "
                    "água, relevo e costa seguem a mesma costa (a regra é a do "
                    "próprio relevo: terra onde a altitude passa de 0 m; áreas "
                    "de terra no nível do mar ou abaixo contam como mar). Com "
                    "ETOPO ou mapa plano, vem dos "
                    "contornos do Natural Earth, mais generalizados; a água ligada ao "
                    "mar a até cerca de 2 km da costa é retirada, para que o mar não "
                    "\"vaze\" para dentro da terra onde o contorno não coincide com a "
                    "costa real. Mapas sem mar não fazem nada disso. "
                    "Os blocos são lidos um de cada vez (cada bloco é descompactado "
                    "inteiro). No desenho, cada pixel da figura recebe uma transparência "
                    "proporcional à parte da célula que é água (reforçada para ficar "
                    "visível): é uma escolha de apresentação, não uma escala exata de "
                    "porcentagem, e um canal estreito aparece como uma faixa suave, "
                    "não com a sua forma exata. Pixels sem observação são tratados "
                    "como terra seca; o efeito disso não foi medido.",
                    "<b>Dados que faltam</b>: se uma camada ligada (rios, lagos "
                    "detalhados, bacias) não tem dados para a região do mapa neste "
                    "computador, um aviso aparece logo abaixo da própria opção, com o "
                    "botão de download e o tamanho do arquivo.",
                    "<b>River names</b>: nomes de rios escritos ao longo do seu "
                    "curso, em itálico e com um contorno claro, como nos mapas "
                    "publicados. Escolha os rios na lista (os maiores primeiro); "
                    "os nomes vêm do Natural Earth (grandes rios, sem download) e, "
                    "com o botão <i>Find more river names</i>, do OpenStreetMap "
                    "(quase todos os rios com nome, inclusive igarapés; pedido uma "
                    "vez por região e guardado no computador). Para cada rio: o "
                    "texto (editável; 'Rio', 'R.' ou nada antes do nome), a "
                    "posição ao longo do curso (<i>auto</i> escolhe um trecho suave, "
                    "longe dos pontos e das caixas) e o lado (acima ou abaixo). "
                    "Tamanho, cor, itálico, <i>Letter spacing</i> (espaço entre as "
                    "letras, para espalhar o nome ao longo de rios longos) e "
                    "<i>Word spacing</i> (espaço entre as palavras, por exemplo entre "
                    "'Rio' e 'Tapajós') valem para "
                    "todos; o nome inteiro é mantido longe dos pontos. <b>Mapas com nomes do "
                    "OpenStreetMap devem citar: '© OpenStreetMap contributors'</b> "
                    "(lembrete na aba Export).",
                    "<b>Boundaries</b>: linha de costa e divisas de estados e/ou "
                    "países, cada uma com cor, estilo de linha (contínua, tracejada, "
                    "traços longos, pontilhada, traço-ponto) e espessura até 6 pt. "
                    "Em mapas grandes, <i>State borders only for</i> desenha as divisas "
                    "de estados só dos países escolhidos (por exemplo, só o Brasil num "
                    "mapa da América do Sul); vazio = todos os países. <i>Coastline "
                    "from</i>: <i>Natural Earth</i> (linha generalizada, boa para "
                    "mapas grandes) ou <i>the relief (Copernicus)</i>, traçada a "
                    "partir do próprio relevo Copernicus, de modo que a linha de "
                    "costa, o relevo e a água aberta seguem a mesma costa; melhor "
                    "para mapas regionais. Sem relevo Copernicus, usa-se o Natural "
                    "Earth.",
                    "<b>Basin emphasis</b>: a(s) bacia(s) do HydroBASINS que contêm os "
                    "pontos. <i>Basin size</i> em termos descritivos (o nível 3 dá, por "
                    "exemplo, todo o Tocantins-Araguaia); escurecer o mapa fora da(s) "
                    "bacia(s); desenhar o contorno.",
                    "<b>Data folder</b>: o que já está no computador e botões para "
                    "baixar rios, bacias e lagos detalhados (com a região e o "
                    "tamanho do arquivo). O download corre em segundo plano, com "
                    "velocidade e tempo restante; se for interrompido, o próximo "
                    "continua de onde parou. Um arquivo baixado pelo navegador e "
                    "colocado na pasta Mapara aparece com o botão <i>Install</i>.",
                    "<b>Space used by Mapará</b> (também em Data folder): quanto "
                    "ocupa cada parte (rios, bacias, lagos, água aberta, blocos de "
                    "relevo, nomes de rios, figuras exportadas), cada uma com um "
                    "botão <i>Remove</i> e a explicação do que acontece depois "
                    "(normalmente, é baixada de novo quando necessária). "
                    "As pastas <i>hydrosheds</i>, <i>.relief_cache</i> e "
                    "<i>exports</i> são pastas de trabalho do Mapará: não guarde "
                    "arquivos seus nelas. <i>Remove</i> apaga somente os arquivos "
                    "de cada conjunto de dados (os arquivos de dados e a descrição "
                    "de cada um), nunca pastas inteiras; arquivos que você colocou "
                    "fora dessas pastas aparecem na conta, mas nunca são apagados. "
                    "Para economizar "
                    "espaço: rios e lagos baixados pelo Mapará são guardados numa "
                    "única cópia compacta (a que os mapas leem; os arquivos "
                    "originais só são apagados depois de a cópia ser conferida); o "
                    "HydroLAKES, que é um arquivo "
                    "mundial, é reduzido às regiões em uso (para um mapa de outra "
                    "região, por exemplo a América Central, o botão de download "
                    "aparece junto à opção de lagos e só essa região é acrescentada); "
                    "e o cache de relevo é limitado a 1 GB: os blocos sem uso há mais "
                    "tempo são apagados automaticamente, nunca os do mapa em que você "
                    "está trabalhando (um mapa que precise de mais de 1 GB funciona "
                    "normalmente; o excesso é retirado depois). Instalações "
                    "anteriores à 0.19 são compactadas uma vez, automaticamente, em "
                    "segundo plano. <b>Lagos compactados pela versão 0.19</b> ficaram "
                    "sem os lagos menores que 1 km²: o programa reconhece essa cópia "
                    "como desatualizada e mostra, junto à opção de lagos, o botão "
                    "para baixá-los de novo. Cópias feitas pela 0.19.1 ou depois, "
                    "que já têm todos os lagos, são reconhecidas e não precisam ser "
                    "baixadas de novo."]),
           H2("Aba 3 · Layout"),
           bullets(["<b>Frame and coordinates</b>: intervalo (<i>auto</i> por padrão: "
                    "escolhido pelo tamanho do mapa e pela largura da figura, cerca "
                    "de um rótulo a cada 3 cm, por exemplo de 10° em 10° num mapa "
                    "continental; ou um valor fixo), formato (48°00′W ou 48°W), "
                    "lados com rótulos em quatro caixas dispostas como o próprio mapa "
                    "(em cima, esquerda, direita, embaixo), latitude na vertical e "
                    "tamanho do texto.",
                    "<b>Grid lines</b>: cor, estilo, espessura e opacidade.",
                    "<b>Legend</b>: mostrar (auto = só com dois ou mais táxons, sempre, "
                    "nunca), posição, itálico, título e tamanho do texto.",
                    "<b>Locator map</b>: mapa da América do Sul com a área do mapa em "
                    "vermelho; posição, tamanho e, opcionalmente, a bacia colorida.",
                    "<b>Scale bar and north arrow</b>: liga/desliga, posição, tamanho "
                    "do texto e o estilo da seta: a do Mapará, com cauda de peixe "
                    "(padrão), ou a clássica.",
                    "<b>Font</b>: Arial, Helvetica ou Times New Roman."]),
           P("As posições (legenda, mapa de localização, escala) usam o mesmo "
             "seletor: <b>auto</b> ou um dos quatro cantos (setas). Em <i>auto</i>, cada elemento vai para o "
             "canto livre que cobre menos pontos.")]

    # 5
    st += [H1("5. A tabela de pontos"),
           P("A aba <b>Points table</b> da área principal lista todos os pontos, com "
             "colunas <b>Include</b> (incluir no mapa), <b>Type loc.</b> (estrela), "
             "<b>Taxon</b> (o grupo usado no mapa: arquivo, gênero ou o nome "
             "completo da espécie), <b>Genus</b>, <b>Species</b> (só o epíteto), "
             "nome (editável), longitude, latitude, arquivo e "
             "<b>Check</b> (avisa pontos fora da área do mapa e posições "
             "duplicadas). O número de pontos incluídos aparece no nome da aba."),
           box(["As mudanças feitas na tabela valem só para o mapa atual. <b>Os "
                "arquivos KML/CSV originais nunca são alterados.</b> As edições "
                "duram enquanto o programa está aberto; fechar o programa ou clicar "
                "em <i>Reset edits</i> volta aos arquivos como estão."],
               title="Importante"),
           P("A coluna <b>Check</b> também avisa, sem mudar nada, problemas de "
             "digitação: gênero ou espécie faltando, epítetos do mesmo gênero muito "
             "parecidos (possível grafia diferente), coordenadas impossíveis "
             "(latitude e longitude trocadas; esses pontos não são desenhados), "
             "pontos em 0,0 e pontos no mar."),
           bullets(["Busca por nome, gênero ou espécie (por exemplo, MNRJ ou 53251).",
                    "<i>Include all / Exclude all</i> para uma espécie ou para "
                    "todas.",
                    "Mais de uma localidade-tipo numa espécie é permitido (ex.: "
                    "síntipos), mas gera um aviso.",
                    "Uma espécie com todos os pontos excluídos some do mapa e da "
                    "legenda; as outras mantêm cores e símbolos.",
                    "<b>Save a copy</b>: baixa os pontos usados no mapa em CSV ou KML, "
                    "útil como registro para o Material Examinado ou para revisores. "
                    "O CSV traz o <i>Type status</i> original e a estrela em colunas "
                    "separadas."])]

    # 6
    st += [H1("6. Prévia e exportação"),
           P("Na aba <b>Preview</b>, o mapa é redesenhado a cada mudança (<i>Live "
             "preview</i>). Para mudar várias coisas de uma vez, desligue-o e use "
             "<i>Redraw now</i>. O <i>Zoom</i> é medido em relação à largura da "
             "janela: 100% ocupa a largura exata (o botão <i>Fit</i> volta a 100%), "
             "e o zoom vai até 400%, com barras de rolagem para percorrer o mapa. "
             "Acima de 100% a prévia é redesenhada com mais resolução, para "
             "continuar nítida. Abaixo do mapa, uma linha "
             "resume a fonte do relevo, o número de pontos e táxons e o tempo de "
             "desenho; avisos aparecem ali e o registro completo fica em "
             "<i>Details</i>."),
           P("Na aba <b>Export</b>: largura da figura (8 cm, 1 coluna; 12 cm, 1,5 "
             "coluna; 17 cm, 2 colunas; ou personalizada), nome do arquivo, formato "
             "e resolução. <b>A largura escolhida é a largura final do arquivo</b>, "
             "já incluindo os rótulos de coordenadas. Antes de criar o arquivo, o "
             "programa mostra a altura resultante, as dimensões em pixels e o "
             "tamanho aproximado, o que ajuda a ver se um mapa alto cabe na página. "
             "Em figuras estreitas (por exemplo, 8 cm, uma coluna), símbolos, "
             "caixas e textos são reduzidos automaticamente na mesma proporção, "
             "com textos nunca menores que 5,5 pt."),
           table([["Formato", "Quando usar"],
                  ["PNG", "Uso geral, apresentações, submissão quando a revista "
                   "aceita PNG."],
                  ["TIFF", "Revistas que pedem TIFF."],
                  ["PDF / SVG", "Para acabamento em Illustrator, Inkscape ou "
                   "Affinity: textos, pontos, rios e fronteiras continuam vetoriais "
                   "e editáveis (o relevo é imagem). Ideal para mover nomes ou "
                   "incluir rótulos de rios à mão."]],
                 [3, 13.4]),
           P("<b>Qualidade.</b> As otimizações de velocidade não reduzem a "
             "qualidade: o relevo é sempre lido com resolução igual ou melhor que a "
             "dos pixels, e os rios só são simplificados abaixo de meio pixel em "
             "PNG/TIFF; em PDF e SVG saem sem nenhuma simplificação."),
           P("<b>Maximum quality</b>: calcula o relevo com o dobro da resolução dos "
             "pixels, a partir da fonte mais detalhada, desenha os rios sem "
             "simplificação e libera 2400 dpi. <b>Atenção:</b> pode levar muitos "
             "minutos, usar muita memória e gerar arquivos de dezenas ou centenas "
             "de MB. A diferença costuma aparecer só com zoom muito grande."),
           P("<i>Create file</i> gera o arquivo e mostra o botão <i>Download</i>. "
             "Uma cópia fica na pasta <i>exports</i>. Use 600 dpi para a maioria "
             "das revistas. Se o mapa mudar depois disso, o arquivo antigo deixa de "
             "ser oferecido e o programa pede para criá-lo de novo."),
           H2("Registro da figura e texto para os Métodos"),
           P("Junto com cada figura, o programa grava um <b>registro</b> em texto "
             "(<i>nome_record.txt</i>, na pasta <i>exports</i>, também com botão de "
             "download). Tudo nele vem do desenho concluído: os pontos dentro da "
             "moldura, fora da moldura, escondidos pelos filtros, excluídos à mão e "
             "recusados na leitura (em formato CSV); as camadas de dados realmente "
             "usadas, com arquivos e versões (versões desconhecidas aparecem como "
             "desconhecidas), e as camadas ligadas mas indisponíveis, que não estão "
             "na figura; créditos obrigatórios, texto para os Métodos e referências. "
             "Desenhado quer dizer dentro da moldura: onde símbolos se sobrepõem, "
             "nem todos são visíveis individualmente."),
           P("Na aba <i>Export</i>, <b>Text for the Methods section</b> traz uma "
             "frase pronta, que cita o Mapará e apenas os dados realmente usados no "
             "mapa atual, com as referências completas. Por exemplo: "
             f"<i>Distribution maps were prepared with Mapará version {VERSION} (Moreira, "
             "2026), using shaded relief from the Copernicus GLO-90 digital "
             "elevation model (European Space Agency, 2021); rivers from HydroRIVERS "
             "(Lehner &amp; Grill, 2013); and the coastline and political borders "
             "from Natural Earth.</i> Adapte-a ao seu texto.")]

    # speed
    st += [H2("Velocidade e mapas grandes"),
           P("O que é baixado ou preparado fica guardado em disco e é reaproveitado:"),
           bullets(["<b>Relevo</b>: guardado em blocos de 1° (Copernicus) ou 15° "
                    "(ETOPO). Mover a área, mudar a margem ou exportar em outra "
                    "resolução reaproveita os blocos já baixados; só o que é novo "
                    "é baixado, e em paralelo.",
                    "<b>Rios e lagos</b>: na primeira vez que o HydroRIVERS ou o "
                    "HydroLAKES são usados, o programa os prepara para leitura "
                    "rápida (mensagem <i>Preparing ... for fast reading</i>, alguns "
                    "minutos, uma vez só). Depois, qualquer área é lida em segundos.",
                    "<b>Camadas prontas ficam na memória</b> enquanto o programa está "
                    "aberto: mudar cores, símbolos, textos, legenda ou moldura "
                    "redesenha em cerca de um segundo.",
                    "Na primeira vez que se faz um mapa da América do Sul inteira, o "
                    "programa baixa uns 400 MB de ETOPO (poucos minutos, conforme a "
                    "conexão). Depois, mapas continentais são tão rápidos quanto os "
                    "regionais."])]

    # 7
    st += [H1("7. Estilos e memória"),
           P("Um <b>estilo</b> guarda toda a aparência (paleta, rios, fronteiras, "
             "textos, cores das espécies etc.), mas não os arquivos de pontos, os "
             "nomes das espécies nem a área do mapa. Use um estilo por trabalho "
             "para que todas as figuras fiquem iguais. Estilos são arquivos .json "
             "na pasta <i>styles</i> e podem ser copiados para outro computador."),
           P("Além disso, o programa lembra automaticamente as últimas "
             "configurações de <b>aparência</b> (paleta, rios, cores, tamanhos "
             "etc.). Ele <b>não</b> reabre o mapa anterior: ao abrir, nenhum "
             "arquivo de pontos está selecionado e a área volta ao enquadramento "
             "automático. As edições do tabela de pontos também não são "
             "lembradas. Isso evita que pontos de um trabalho antigo entrem, sem "
             "você perceber, num mapa novo.")]

    # 8
    st += [H1("8. Dados utilizados e como citá-los"),
           P("Ao publicar um mapa, cite as fontes das camadas usadas e confira os "
             "termos atuais de cada provedor:"),
           table([["Camada", "Fonte e citação sugerida"],
                  ["Relevo", "Copernicus DEM GLO-90. © DLR e.V. 2010-2014 e © Airbus "
                   "Defence and Space GmbH 2014-2018, fornecido no âmbito do "
                   "COPERNICUS pela União Europeia e ESA."],
                  ["Nomes de rios", "Natural Earth; opcionalmente OpenStreetMap "
                   "(crédito exigido: '© OpenStreetMap contributors')."],
                  ["Água aberta (opcional)", "JRC Global Surface Water - Pekel, "
                   "J.-F. et al. (2016) Nature 540: 418-422. Crédito exigido no "
                   "mapa: 'Source: EC JRC/Google'."],
                  ["Rios e bacias", "HydroRIVERS e HydroBASINS (HydroSHEDS). "
                   "Lehner, B. &amp; Grill, G. (2013) Global river hydrography and "
                   "network routing: baseline data and new approaches to study the "
                   "world's large river systems. <i>Hydrological Processes</i> "
                   "27(15): 2171-2186."],
                  ["Lagos (detalhados)", "HydroLAKES. Messager, M.L., Lehner, B., "
                   "Grill, G., Nedeva, I. &amp; Schmitt, O. (2016) Estimating the "
                   "volume and age of water stored in global lakes using a "
                   "geo-statistical approach. <i>Nature Communications</i> 7: "
                   "13603."],
                  ["Linha de costa, fronteiras, mapa de localização, grandes lagos",
                   "Natural Earth (naturalearthdata.com), domínio público; o "
                   "programa usa a versão oficial 5.1.2."],
                  ["Relevo em mapas grandes / com oceano", "ETOPO 2022. NOAA "
                   "National Centers for Environmental Information (2022) ETOPO "
                   "2022 15 Arc-Second Global Relief Model. doi:10.25921/fd45-gt74"]],
                 [4, 12.4]),
           P("A seção 9 traz uma frase-modelo para Material e Métodos.")]

    # 9 citation
    st += [H1("9. Como citar o Mapará"),
           P("Se usar o Mapará numa publicação, cite o programa e a versão "
             "(a versão aparece abaixo do nome, no alto da barra lateral):"),
           box([f"Moreira, C. R. (2026) <i>Mapará: mapas rápidos de distribuição "
                f"de peixes</i>. Versão {VERSION}. Programa de computador.",
                Spacer(1, 4),
                f"<i>Em inglês:</i> Moreira, C. R. (2026) <i>Mapará: mapas rápidos "
                f"de distribuição de peixes</i>. Version {VERSION}. Computer "
                f"software."], title="Citação"),
           P("A mesma citação aparece na aba <i>Export</i>, com um botão para "
             "copiar, e fica gravada dentro dos arquivos exportados (metadados "
             "do PNG, TIFF, PDF e SVG)."),
           P("Exemplo de frase para Material e Métodos:"),
           box([f"<i>\"Distribution maps were produced with Mapará v{VERSION} "
                f"(Moreira, 2026), using Copernicus DEM GLO-90 relief, HydroRIVERS "
                f"(Lehner &amp; Grill, 2013) and Natural Earth coastline and "
                f"boundaries.\"</i>"]),
           P("Cite também as fontes das camadas usadas (seção 8)."),
           H2("Assinatura gráfica"),
           P("Os mapas feitos com o Mapará têm dois detalhes de desenho próprios, "
             "que não alteram nenhum dado:"),
           bullets(["um pequeno traço diagonal (cerca de 1 mm) saindo do canto "
                    "inferior direito da moldura. Como as marcas de coordenadas são "
                    "sempre perpendiculares à moldura, ele nunca se confunde com "
                    "uma delas; por isso também nunca há marcas de coordenadas "
                    "exatamente nos cantos;",
                    "a seta do norte com a base bifurcada, como a cauda de um "
                    "peixe."]),
           P("A seta clássica pode ser escolhida em <i>Scale bar and north "
             "arrow</i>. O traço diagonal está sempre presente; se for preciso, ele "
             "pode ser apagado em qualquer editor de imagem.")]

    # 10
    st += [H1("10. Limitações conhecidas"),
           bullets(["Projeção geográfica simples (latitude/longitude) com correção "
                    "de proporção pela latitude média. A barra de escala vale para a "
                    "latitude média do mapa. Em mapas regionais a diferença nas bordas "
                    "é pequena, mas em mapas muito altos ela cresce muito: num mapa de "
                    "13°N a 56°S, uma mesma distância leste-oeste no terreno aparece "
                    "no desenho cerca de 1,7 vez mais longa no extremo sul do que na "
                    "latitude de referência. O mapa não serve para medir áreas ou "
                    "distâncias com precisão.",
                    "Cores padrão dos táxons seguem a posição na lista (o primeiro "
                    "táxon é vermelho, o segundo azul...); por isso, ao filtrar, um "
                    "táxon sem cor escolhida pode mudar de cor. Cores escolhidas à mão "
                    "ficam presas ao nome do táxon.",
                    "A espessura dos rios representa a área de drenagem, não a "
                    "largura real (para rios largos, use <i>open water</i>); "
                    "igarapés muito pequenos podem não constar do HydroRIVERS.",
                    "Um arquivo de relevo próprio em outro sistema de coordenadas "
                    "(por exemplo UTM) é reprojetado; sem informação de sistema de "
                    "coordenadas, ele é recusado.",
                    "O Copernicus não tem fundo oceânico; para mostrá-lo, use o "
                    "ETOPO 2022 (automático em mapas grandes) com a paleta "
                    "continental.",
                    "As fronteiras do Natural Earth são simplificadas; em mapas "
                    "muito locais podem não coincidir exatamente com os rios.",
                    "Em aglomerados muito densos, alguns nomes ainda podem precisar "
                    "de ajuste manual no SVG/PDF.",
                    "Nomes de rios muito longos em rios curtos, ou em mapas muito "
                    "cheios, podem precisar de posição manual ou de acabamento no "
                    "SVG/PDF.",
                    "O mapa de localização mostra a América do Sul por padrão.",
                    "A interface está em inglês (tradução prevista)."])]

    # 10
    st += [H1("11. Uso pela linha de comando (avançado)"),
           P("Tudo o que a interface faz também pode ser feito pela linha de "
             "comando, com <i>relief_map.py</i> (o mesmo motor da interface, na "
             "pasta <i>mapara</i>), útil para gerar muitas figuras em série. "
             "Exemplo:"),
           code("python3 relief_map.py --kml especie.kml --rivers . --borders states \\\n"
                "    --inset auto --basins . --basin-shade 0.3 --scalebar \\\n"
                "    --north-arrow --style meu_estilo.json -o figura1.pdf"),
           P("A lista completa de opções aparece com "
             "<font name='Courier'>python3 relief_map.py --help</font> "
             "(no Windows, <font name='Courier'>py -3</font> em vez de "
             "<font name='Courier'>python3</font>). Os estilos salvos na interface "
             "podem ser usados com <font name='Courier'>--style</font>.")]

    # 11
    st += [H1("12. Pastas e arquivos do programa"),
           table([["Item", "O que contém", "Pode apagar?"],
                  ["mapara", "O código do programa", "Não"],
                  ["hydrosheds", "Rios, bacias e lagos baixados pelo Mapará; em "
                   "<i>hydrosheds/prepared</i>, a cópia compacta de rios e lagos que "
                   "os mapas leem (dados principais, não cache)",
                   "Pelo painel <i>Space used</i>; serão baixados de novo quando "
                   "necessários"],
                  [".relief_cache", "Relevo baixado (copernicus, etopo, limitado a "
                   "1 GB), blocos de água aberta, nomes de rios pedidos ao "
                   "OpenStreetMap",
                   "Sim; será baixado de novo quando necessário"],
                  ["natural_earth", "Fronteiras e lagos baixados",
                   "Sim; será baixado de novo"],
                  ["styles", "Estilos salvos (.json)", "Só se não quiser mais"],
                  ["exports", "Cópias das figuras exportadas", "Sim"],
                  [".uploads", "Cópias dos arquivos de pontos adicionados",
                   "Sim; somem da lista de reutilização"],
                  [".last_session.json", "Últimas configurações de aparência",
                   "Sim; o programa reabre com o padrão"]],
                 [3.6, 7.6, 5.2]),
           P("Pastas que começam com ponto ficam ocultas. No Mac, Cmd + Shift + . "
             "(ponto) mostra-as no Finder; no Windows, <i>Exibir → Itens "
             "ocultos</i> no Explorador de Arquivos.")]

    # 12
    st += [H1("13. Histórico de versões"),
           table([["Versão", "Novidades"],
                  ["0.1", "Motor de desenho: relevo, pontos, moldura, rios, "
                   "fronteiras, mapa de localização."],
                  ["0.2", "Interface (então chamada Mapa do Peixe): ajuda sobre formatos, nomes dos "
                   "pontos, tamanhos de texto separados, zoom da prévia."],
                  ["0.2.1", "Correção da opção de legenda <i>always</i>."],
                  ["0.3", "Escurecer fora da bacia, contorno da bacia, moldura "
                   "que não se move ao desligar o enquadramento automático, "
                   "afastamento de nomes, memória da sessão, reutilização de "
                   "arquivos, painel de dados."],
                  ["0.4", "Grade configurável, restaurar/apagar estilos, versão "
                   "Windows, leitura de CSV do Excel (ANSI)."],
                  ["0.5", "Painel de pontos: incluir/excluir, mudar a "
                   "localidade-tipo, editar nomes, busca, avisos e cópia dos "
                   "pontos usados."],
                  ["0.6", "Novo nome: Peixada. Linha de costa. Cada arquivo é um "
                   "táxon separado (com tamanho próprio por táxon). Arquivos "
                   "anteriores não são mais selecionados automaticamente e o mapa "
                   "anterior não é reaberto."],
                  ["0.7", "Velocidade: relevo guardado em blocos e baixado em "
                   "paralelo; ETOPO 2022 automático para mapas grandes (com fundo "
                   "oceânico); rios e lagos preparados uma vez para leitura rápida; "
                   "camadas mantidas em memória entre redesenhos. Escolha da fonte "
                   "de relevo em <i>Elevation data</i>."],
                  ["0.7.1", "Fonte de relevo automática definida pela resolução de "
                   "exportação (ETOPO só quando não há perda de detalhe); rios "
                   "sem simplificação em PDF/SVG; opção <i>Maximum quality</i>; "
                   "posicionamento dos nomes dos pontos muito mais rápido."],
                  ["0.7.2", "Fronteiras com cor, estilo de linha e espessura (até "
                   "6 pt) separados para países e estados; seção <i>Legend</i> "
                   "com nomes dos táxons, texto da estrela e título."],
                  ["0.8", "Nova interface: abas 1 · Points, 2 · Map e 3 · Layout na "
                   "barra lateral e Preview, Points table e Export na área "
                   "principal; fileira padrão cor/estilo/espessura para todas as "
                   "linhas; seletor de canto único; rótulos das coordenadas em "
                   "caixas; Basin emphasis; larguras de revista (8, 12, 17 cm), "
                   "com a largura final do arquivo igual à escolhida; tamanho da "
                   "figura mostrado antes de exportar."],
                  ["0.8.1", "Botões de estilo (Save, Reset, Delete) numa fileira "
                   "própria, com ícone e texto."],
                  ["0.9", "Opção de mapa sem relevo (terra e mar planos); estrela da "
                   "localidade-tipo maior por padrão, com tamanho ajustável; zoom "
                   "da prévia até 400%, nítido e com rolagem."],
                  ["0.9.1", "Intervalo das coordenadas automático; zoom em relação "
                   "à largura da janela, com botão Fit; seletores de cor sempre "
                   "mostrando a cor em uso; espessuras dos rios lado a lado."],
                  ["0.10", "Colunas de gênero e espécie (juntas ou separadas, "
                   "inclusive Darwin Core) com painel Columns; agrupamento por "
                   "arquivo, gênero ou espécie e filtros Show only; formatos de "
                   "nome na legenda; cor por gênero e símbolo por espécie; cores "
                   "ligadas ao nome do táxon; novas verificações na tabela de "
                   "pontos."],
                  ["0.10.1", "Abaixo de cada arquivo, um resumo do que foi lido "
                   "(gêneros, espécies e exemplos) e aviso quando nenhum nome de "
                   "espécie é lido; escolhas de colunas lembradas por arquivo e "
                   "conjunto de colunas; cópia dos pontos inclui o epíteto."],
                  ["0.10.2", "Aparência padrão pela posição no mapa (1º táxon = "
                   "círculo vermelho); só as escolhas feitas por você ficam "
                   "ligadas ao nome; botões de estilo com texto completo."],
                  ["0.11", "Novo nome: Mapará - mapas rápidos para distribuição de "
                   "peixes neotropicais - e novo logotipo; citação na aba Export, "
                   "com botão de copiar, e gravada nos arquivos exportados; seta "
                   "do norte com cauda de peixe; assinatura gráfica no canto da "
                   "moldura; sem marcas de coordenadas nos cantos; sem emojis na "
                   "interface."],
                  ["0.11.1", "Correção: arquivos escolhidos em 'reuse files added "
                   "before' podiam ser desmarcados sozinhos (mapa com 0 pontos) "
                   "quando se mexia na tela enquanto o mapa era desenhado."],
                  ["0.11.2", "Correção: um arquivo reaberto podia perder as colunas de "
                   "coordenadas (todas as linhas puladas). As escolhas de colunas "
                   "agora são detectadas de novo a cada abertura, e se as colunas "
                   "escolhidas não puderem ser lidas, as detectadas são usadas."],
                  ["0.11.3", "Correção: com nomes da legenda vazios, os táxons se "
                   "misturavam (cor por gênero e símbolo por espécie); figuras "
                   "estreitas com símbolos, caixas e textos proporcionais; na "
                   "tabela de pontos, Species é o epíteto e Taxon o nome completo; "
                   "nome MAPARÁ em maiúsculas e logotipo sempre visível."],
                  ["0.12", "Revisão interna do código, sem mudanças de uso: o "
                   "programa foi reorganizado em módulos (pasta mapara), o desenho "
                   "do mapa dividido em etapas curtas, os pontos passam direto da "
                   "interface para o motor (sem arquivo temporário), todas as "
                   "regras sobre configurações ficaram num só lugar, e um conjunto "
                   "de 60 testes automáticos verifica leitura de arquivos, "
                   "agrupamentos, legendas, estilos, exportação e os erros já "
                   "corrigidos. Download dos dados do HydroSHEDS (rios, bacias e "
                   "lagos) de dentro do programa, com barra de progresso; se um "
                   "dado ligado não estiver disponível, o mapa é desenhado sem "
                   "ele, com aviso, em vez de dar erro."],
                  ["0.13", "Novo nome: Mapará - mapas rápidos de distribuição de "
                   "peixes. Interface nas cores do logotipo, cabeçalho compacto, "
                   "seções com estado na aba Points, lista compacta de arquivos e "
                   "de táxons (símbolos mostrados pela forma, cores padrão seguras "
                   "para daltônicos ou em cinza), avisos reunidos sob o mapa, "
                   "primeira tela com dados de exemplo, ajustes avançados "
                   "escondidos, três estilos prontos; downloads em segundo plano, "
                   "com velocidade, tempo restante, retomada e instalação de "
                   "arquivos baixados pelo navegador."],
                  ["0.13.1", "Cores escuras como no projeto visual; barra lateral "
                   "mais larga; menos espaço vazio no alto; linhas de arquivos e "
                   "táxons reorganizadas para que nenhum texto fique cortado."],
                  ["0.13.2", "Correção: um download interrompido por falta de espaço "
                   "em disco deixava dados pela metade que pareciam instalados e "
                   "causavam erro no mapa. Agora o espaço livre é verificado "
                   "antes, a descompactação só vale quando completa, arquivos "
                   "incompletos não são aceitos, índices danificados são refeitos "
                   "sozinhos e o arquivo já baixado é mantido para tentar de novo."],
                  ["0.14", "Camada opcional Open water (JRC Global Surface Water): "
                   "largura real de rios largos e rias, lagos de várzea, com "
                   "escolha da permanência da água; download em blocos, em "
                   "segundo plano; lembrete do crédito na exportação."],
                  ["0.14.1", "Correção: cópias do HydroBASINS com um índice espacial "
                   "(.sbn) ilegível causavam erro no destaque da bacia; agora o "
                   "arquivo é lido sem esse índice."],
                  ["0.14.2", "Correção: um erro raro ao desenhar o mapa "
                   "('get_renderer'), quando dois desenhos aconteciam ao mesmo "
                   "tempo (por exemplo, duas abas abertas); a mensagem repetida "
                   "sobre o índice .sbn não aparece mais no Terminal."],
                  ["0.15", "Um só menu 'Lakes and water surfaces' (nenhum, lagos "
                   "grandes, lagos detalhados ou água aberta), com ajuda ao passar "
                   "o mouse; painel de cor dos táxons com a paleta e as cores "
                   "usadas recentemente, um clique cada; seta do norte clássica "
                   "como opção (a de cauda de peixe continua o padrão)."],
                  ["0.16", "Nomes de rios ao longo do curso (Natural Earth e, "
                   "opcionalmente, OpenStreetMap), com texto, posição e lado "
                   "ajustáveis; lembrete do crédito do OpenStreetMap."],
                  ["0.17", "Revisão de correção e velocidade (após avaliação "
                   "externa): leitura estrita de coordenadas, com linhas recusadas e "
                   "motivos nos avisos; status de tipo preservado (a estrela não "
                   "vira 'holótipo'); síntipos reconhecidos, paralectótipos não; "
                   "arquivo exportado nunca oferecido depois de o mapa mudar; relevo "
                   "próprio em UTM reprojetado; região certa dos dados quando há "
                   "várias; rótulos de coordenadas distintos (47,25°W); água aberta "
                   "com o limiar aplicado a 30 m; fundo do mar nunca pintado como "
                   "terra; estilos completos; moldura sem assinatura como opção; "
                   "mapas simples e com água aberta muito mais rápidos."],
                  ["0.17.1", "Correção: com blocos de água aberta de versões "
                   "anteriores no computador, o mapa dava erro em vez de ser "
                   "desenhado sem a água aberta até o novo download."],
                  ["0.18", "Projetos (.mapara): salvar e reabrir um mapa exatamente, "
                   "com os pontos, as edições da tabela, a área e todas as "
                   "configurações; registro de cada figura exportada (pontos usados "
                   "e excluídos, dados e versões, créditos, referências); texto "
                   "para os Métodos gerado a partir dos dados usados; Natural Earth "
                   "fixado na versão 5.1.2; assinatura sempre presente."],
                  ["0.18.1", "Manutenção antes do teste com colegas: importação de "
                   "projetos segura (nada é gravado se o arquivo for inválido; nenhum "
                   "arquivo é substituído); abrir um projeto substitui o mapa anterior; "
                   "relevo próprio identificado e nunca trocado sem aviso; o projeto "
                   "guarda também formato, dpi e qualidade; mudar o formato invalida o "
                   "arquivo exportado; registro da figura e texto dos Métodos a partir "
                   "do que foi desenhado; estrela preservada ao reimportar o CSV; "
                   "avisos com botão de download junto às camadas sem dados; água "
                   "aberta só sobre a terra; divisas de estados por país; espaçamento "
                   "das letras nos nomes de rios."],
                  ["0.19", "Espaço em disco: rios e lagos numa única cópia compacta, "
                   "HydroLAKES reduzido às regiões em uso, cache de relevo limitado "
                   "a 1 GB, painel 'Space used' com botões para remover; água aberta "
                   "sem o mar da costa (máscara do relevo Copernicus ou limpeza "
                   "junto à costa); linha de costa traçada do relevo como opção; "
                   "espaço entre palavras nos nomes de rios."],
                  ["0.19.1", "Correções de segurança dos dados: <i>Remove</i> apaga "
                   "só os arquivos do próprio Mapará; a compactação só atua sobre "
                   "dados baixados pelo programa e confere a cópia antes de apagar "
                   "o original; lagos pequenos (a partir de 10 ha) mantidos; "
                   "projetos não herdam o relevo próprio de outro mapa e guardam a "
                   "exigência de relevo ao serem salvos de novo; configuração de "
                   "qualidade máxima não depende de Advanced; projetos validados por "
                   "inteiro; registro dos lagos conforme o que foi desenhado. "
                   "Interface: salvar projeto com um clique; a tabela de pontos não "
                   "volta mais para o mapa a cada exclusão; tamanhos do painel "
                   "Space used medidos no máximo uma vez por minuto."],
                  ["0.19.2", "Correções: projetos com qualquer escolha dos controles "
                   "abrem de novo, e valores impossíveis são recusados; cópias "
                   "compactas conferidas lendo todos os dados, com impressão digital "
                   "da origem; Remove apaga só os arquivos de cada conjunto de "
                   "dados; lagos compactados pela 0.19 reconhecidos como "
                   "desatualizados; Instalar.bat e Mapas.bat usam a mesma versão "
                   "testada do Python."],
                  ["0.19.3", "Versão numa linha própria abaixo do subtítulo; lagos "
                   "compactados pela 0.19.1 reconhecidos como completos (sem novo "
                   "download); no Mac, Instalar.command e Mapas.command usam a "
                   "mesma versão testada do Python (3.13, 3.12 ou 3.11) quando "
                   "presente."],
                  ["0.19.4", "Downloads só são guardados completos (o tamanho "
                   "recebido é conferido e, se a conexão cair, o download "
                   "continua de onde parou); blocos de relevo ETOPO conferidos uma "
                   "vez depois de baixados e baixados de novo sozinhos se "
                   "estiverem danificados; se o relevo não puder ser obtido, o "
                   "mapa é desenhado sem relevo, com aviso, em vez de dar erro."],
                  ["0.19.5", "KML: campos escritos na descrição dos marcadores "
                   "('Campo: valor' ou tabela HTML) são lidos como colunas; no "
                   "estilo em tons de cinza, o retângulo do mapa de localização fica "
                   "cinza; buscas de dados mais rápidas (a pasta do cache não é mais "
                   "percorrida a cada clique)."],
                  ["0.19.6", "Barra lateral volta a rolar normalmente com muitas "
                   "seções abertas; bloco de relevo Copernicus danificado no "
                   "computador é refeito sozinho; se o relevo falhar, o aviso e o "
                   "registro dizem qual fonte falhou (por exemplo, o seu arquivo de "
                   "relevo) e a linha de estado mostra 'No relief'; texto de Métodos "
                   "só com vírgulas; coluna 'type_category' (planilha do portal da "
                   "coleção) reconhecida como status de tipo."],
                  ["0.19.7", "Arquivos de relevo próprios na pasta my_relief, escolhidos "
                   "num menu; o seu arquivo tem prioridade e o relevo do Mapará completa "
                   "o resto do mapa; arquivos que não são de elevação são recusados com "
                   "aviso; Reset volta ao relevo do Mapará. Exportações grandes usam "
                   "muito menos memória, e o programa avisa antes se a figura não cabe "
                   "na memória do computador; TIFF comprimido. Correção importante: "
                   "latitudes como '22 45 30 S' agora são lidas como sul. Painel "
                   "Columns mostra as colunas em uso; versões testadas das bibliotecas "
                   "fixadas; segundo exemplo (Scleromystax, duas espécies, KML)."],
                  ["0.19.8", "Correções: cada exportação tem a sua própria cópia para "
                   "download (duas abas não trocam mais figuras entre si); o aviso de "
                   "memória considera o mapa configurado, não a última pré-visualização; "
                   "arquivos de relevo com valores baixos ou de 8 bits são usados (com "
                   "aviso), só imagens coloridas são recusadas; se o relevo que "
                   "completa o mapa não puder ser obtido, o relevo do seu arquivo é "
                   "mantido e o resto fica sem relevo. Mapa de localização com divisas "
                   "de países em linhas pretas finas."],
                  ["0.19.9", "Correções: quando o relevo que completa o mapa falha, o "
                   "registro da figura lista o seu arquivo e a fonte que falhou, e o "
                   "redesenho tenta de novo; cada exportação é desenhada direto no seu "
                   "próprio arquivo (exportações simultâneas não se misturam); limpeza "
                   "das cópias de download restrita à própria sessão."]],
                 [2, 14.4])]
    return st


if __name__ == "__main__":
    build(OUT / "MANUAL_Mapara.pdf", "Manual", manual_story())
    build(OUT / "INSTALACAO_Mac.pdf", "Instalação no macOS", install_story("mac"))
    build(OUT / "INSTALACAO_Windows.pdf", "Instalação no Windows",
          install_story("win"))
    print("ok")
