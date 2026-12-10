"""Builds the four installation guides (macOS and Windows, Portuguese and
English) into docs/:

    cd docs/source/guides && python3 build_guides.py

Needs reportlab and pypdf (pip install reportlab pypdf). Uses Liberation Sans
when installed (as on most Linux systems), otherwise Helvetica."""
import re
import sys
from pathlib import Path

from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image as RLImage, KeepTogether, ListFlowable, ListItem,
                                PageBreak, Paragraph, Preformatted, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]                     # the program folder
OUT = ROOT / "docs"
LOGO = ROOT / "docs" / "images" / "mapara_logo_dark.png"
VERSION = re.search(r'VERSION = "([^"]+)"',
                    (ROOT / "mapara" / "meta.py").read_text(encoding="utf-8")).group(1)

# ------------------------------------------------------------------ design
_FONTS = "/usr/share/fonts/truetype/liberation/LiberationSans-{}.ttf"
try:
    for name, f in (("LS", "Regular"), ("LS-B", "Bold"), ("LS-I", "Italic"),
                    ("LS-BI", "BoldItalic")):
        pdfmetrics.registerFont(TTFont(name, _FONTS.format(f)))
    pdfmetrics.registerFontFamily("LS", normal="LS", bold="LS-B", italic="LS-I",
                                  boldItalic="LS-BI")
    BODY, BOLD = "LS", "LS-B"
except Exception:                          # noqa: BLE001 - no Liberation Sans here
    BODY, BOLD = "Helvetica", "Helvetica-Bold"

NAVY = colors.HexColor("#1D3A57")
LINK = colors.HexColor("#1D6C8A")
HEAD_BG = colors.HexColor("#E3E8EE")
NOTE = colors.HexColor("#EEF4F8")
WARN = colors.HexColor("#FBF0E3")
GREY = colors.HexColor("#777777")

STY = {
    "p": ParagraphStyle("p", fontName=BODY, fontSize=10, leading=13.4, spaceAfter=6),
    "title": ParagraphStyle("title", fontName=BOLD, fontSize=26, leading=30,
                            textColor=NAVY, alignment=TA_CENTER, spaceAfter=6),
    "subtitle": ParagraphStyle("subtitle", fontName=BODY, fontSize=13, leading=17,
                               textColor=colors.HexColor("#555555"), alignment=TA_CENTER),
    "h1": ParagraphStyle("h1", fontName=BOLD, fontSize=16, leading=20, textColor=NAVY,
                         spaceBefore=14, spaceAfter=8, keepWithNext=1),
    "cell": ParagraphStyle("cell", fontName=BODY, fontSize=9, leading=11.5),
    "cellb": ParagraphStyle("cellb", fontName=BOLD, fontSize=9, leading=11.5),
    "li": ParagraphStyle("li", fontName=BODY, fontSize=10, leading=13.4),
    "boxt": ParagraphStyle("boxt", fontName=BOLD, fontSize=10, leading=13, spaceAfter=3),
    "code": ParagraphStyle("code", fontName="Courier", fontSize=9, leading=11,
                           leftIndent=12, spaceBefore=2, spaceAfter=6),
}


def P(t, st="p"):
    return Paragraph(t, STY[st])


def H1(t):
    return P(t, "h1")


def code(t):
    return Preformatted(t, STY["code"])


def bullets(items, numbered=True):
    return ListFlowable([ListItem(P(i, "li"), spaceAfter=3) for i in items],
                        bulletType="1" if numbered else "bullet",
                        bulletFontName=BODY, bulletFontSize=9.5, leftIndent=16,
                        spaceAfter=6)


def box(paragraphs, bg=NOTE, title=None):
    inner = ([P(title, "boxt")] if title else []) + [P(t) for t in paragraphs]
    t = Table([[inner]], colWidths=[16.4 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                           ("TOPPADDING", (0, 0), (-1, -1), 7),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return KeepTogether([Spacer(1, 4), t, Spacer(1, 8)])


def table(rows, widths, header=True):
    data = [[P(c, "cellb" if (header and r == 0) else "cell") for c in row]
            for r, row in enumerate(rows)]
    t = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if header else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DCE3")),
          ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if header:
        st.append(("BACKGROUND", (0, 0), (-1, 0), HEAD_BG))
    t.setStyle(TableStyle(st))
    return KeepTogether([t, Spacer(1, 8)])


def link(url, text):
    return f'<a href="{url}" color="#1D6C8A">{text}</a>'


def cover(lines):
    out = [Spacer(1, 3.2 * cm)]
    if LOGO.exists():
        im = Image.open(LOGO)
        w = 9 * cm
        out += [RLImage(str(LOGO), width=w, height=w * im.height / im.width),
                Spacer(1, 0.8 * cm)]
    out += [P("MAPARÁ", "title"), P("mapas rápidos de distribuição de peixes", "subtitle"),
            Spacer(1, 0.4 * cm), P(lines[0], "subtitle"), P(lines[1], "subtitle"),
            Spacer(1, 0.6 * cm), P(lines[2], "subtitle")]
    return out


def build(path, title, story, lang):
    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(BODY, 8)
        canvas.setFillColor(GREY)
        canvas.drawString(2 * cm, 1.2 * cm, f"Mapará {VERSION} · {title}")
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"{doc.page}")
        canvas.restoreState()
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2.3 * cm,
                            rightMargin=2.3 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
                            title=f"Mapará: {title}", author="Cristiano Rangel Moreira",
                            subject=f"Mapará {VERSION}", lang=lang)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


# ------------------------------------------------------------------ text
PY_PAGE = "https://www.python.org/downloads/release/python-31317/"
PY_LINK = link(PY_PAGE, "python.org/downloads/release/python-31317")

T = {}
T["pt"] = dict(
    lang="pt-BR",
    title=lambda mac: "Instalação no macOS" if mac else "Instalação no Windows",
    cover=lambda mac: [f"Guia de instalação para {'macOS' if mac else 'Windows'}",
                       f"versão {VERSION}",
                       "Programa para mapas de distribuição em sistemática de peixes"],
    before="Antes de começar",
    before_p1=lambda mac: (
        "O Mapará roda no seu próprio computador. Você usa o programa pelo navegador ("
        + ("Safari, Chrome, Firefox" if mac else "Chrome, Firefox, Edge")
        + "), mas <b>os seus arquivos de pontos são processados só no seu computador</b> e "
        "não são enviados a lugar nenhum. O programa usa a internet apenas para baixar "
        "camadas de dados e, se você pedir, nomes de rios. O endereço <b>127.0.0.1</b> "
        "significa \"este computador\"."),
    before_p2=("A instalação é feita <b>uma única vez</b> por computador: instalar o Python, "
               "colocar a pasta do programa no lugar e instalar as bibliotecas. Depois você "
               "abre o programa e, se quiser, baixa de dentro dele os dados de rios, bacias e "
               "lagos."),
    need=lambda mac: [["Você vai precisar de", ""],
                      ["Sistema", "macOS 13 ou mais recente" if mac else
                       "Windows 10 ou 11 (64 bits)"],
                      ["Internet", "Na instalação e na primeira vez que fizer o mapa de uma "
                       "região nova (download do relevo)"],
                      ["Espaço em disco", "Cerca de 2–3 GB (bibliotecas, dados hidrográficos e "
                       "relevo guardado em disco). Mapas da América do Sul inteira somam uns "
                       "400 MB de relevo ETOPO."]],
    need_note="É necessário usar uma conta com permissão para instalar programas.",
    have_py=lambda mac: ("<b>Se o computador já tem Python</b>, confira a versão. "
                         + ("No Terminal, digite <font name='Courier'>python3 --version</font>."
                            if mac else "No Prompt de Comando, digite "
                            "<font name='Courier'>py --version</font>.")
                         + " Se aparecer 3.13 ou 3.14, não é preciso instalar outro: siga "
                         "para o passo 2."
                         + (" Confira apenas se o <i>Install Certificates.command</i> da "
                            "pasta Aplicativos → Python dessa versão já foi executado (veja o "
                            "item 3 abaixo)." if mac else "")),
    s1="1. Instalar o Python",
    py_mac=[f"Abra a página do Python 3.13.17 ({PY_LINK}) e, na seção Files, baixe o "
            "<b>macOS installer</b> (<i>python-3.13.17-macos11.pkg</i>). Use a 3.13. O Mapará "
            "também funciona com a 3.14.",
            "Abra o arquivo baixado (<i>.pkg</i>) e siga o instalador com as opções padrão.",
            "Ao terminar, o Finder abre a pasta <b>Aplicativos → Python 3.13</b>. Dê duplo "
            "clique em <b>Install Certificates.command</b>. Uma janela do Terminal abre, "
            "trabalha alguns segundos e termina. <b>Não pule este passo</b>: sem ele os "
            "downloads automáticos falham.",
            "Para conferir: abra o <b>Terminal</b> (Cmd + Espaço, digite <i>Terminal</i>, Enter) "
            "e digite:"],
    py_win=[f"Abra a página do Python 3.13.17 ({PY_LINK}) e, na seção Files, baixe o "
            "<b>Windows installer (64-bit)</b> (<i>python-3.13.17-amd64.exe</i>). Use a 3.13. "
            "O Mapará também deve funcionar com a 3.14, mas ainda não foi testado.",
            "Abra o instalador. <b>Na primeira tela, marque a caixa \"Add python.exe to "
            "PATH\"</b> (fica na parte de baixo) e só depois clique em <b>Install Now</b>.",
            "Se aparecer no final a opção <i>Disable path length limit</i>, clique nela "
            "(recomendado).",
            "Para conferir: abra o <b>Prompt de Comando</b> (tecla Windows, digite <i>cmd</i>, "
            "Enter) e digite:"],
    py_ok=lambda mac: ("Deve aparecer <i>Python 3.13.17</i> (ou outra 3.13.x). "
                       + ("Se aparecer <i>command not found</i>, o Python 3.13" if mac else
                          "Se aparecer uma mensagem de erro em vez da versão, o Python 3.13")
                       + " ainda não está instalado neste computador. Refaça os itens 1 a 3."),
    attention="Atenção",
    store=("Se ao digitar <i>python</i> abrir a <b>Microsoft Store</b>, o Python do python.org "
           "não foi instalado ou a caixa \"Add python.exe to PATH\" não foi marcada. Rode o "
           "instalador de novo e marque a caixa. Também é possível desligar o atalho da Store "
           "em <i>Configurações → Aplicativos → Configurações avançadas de aplicativos → "
           "Aliases de execução de aplicativo</i>."),
    s2="2. Colocar a pasta do programa no lugar",
    already_mac=("Se você já descompactou o zip, confira apenas se a pasta Mapara está num lugar "
                 "fixo, fora de Downloads, e siga para o passo 3."),
    already_win=("Se você já extraiu o zip sem marcar Desbloquear, apague a pasta Mapara e refaça "
                 "este passo desde o início."),
    place_mac=[f"Dê duplo clique no arquivo <b>Mapara_mac_v{VERSION}.zip</b>. O Mac cria a "
               "pasta <b>Mapara</b>.",
               "Mova essa pasta para <b>Documentos</b> (ou outro local fixo). Evite a pasta "
               "Downloads. Se o iCloud Drive do seu Mac sincroniza as pastas Desktop e "
               "Documentos, use outra pasta, por exemplo a sua pasta de usuário."],
    place_win=["Antes de extrair, clique com o botão direito no zip → <b>Propriedades</b>, "
               "marque <b>Desbloquear</b> e clique em OK. Assim o Windows não bloqueia os "
               "arquivos do Mapará.",
               f"Clique com o botão direito em <b>Mapara_windows_v{VERSION}.zip</b> → "
               "<b>Extrair tudo...</b> → escolha <b>Documentos</b> → Extrair. Se o OneDrive "
               "do seu computador faz backup da pasta Documentos, extraia em outra pasta, por "
               "exemplo a sua pasta de usuário (C:\\Users\\seu nome). O Mapará grava vários GB "
               "dentro da própria pasta, o que pode encher o OneDrive e bloquear arquivos "
               "durante a sincronização.",
               "Confira que existe a pasta <b>Documentos\\Mapara</b> com os arquivos dentro."],
    zipwarn=("<b>Não rode o programa de dentro do zip.</b> O Windows deixa abrir um zip como se "
             "fosse uma pasta, mas os arquivos .bat não funcionam assim. Sempre use "
             "<i>Extrair tudo</i> primeiro."),
    contents="Conteúdo da pasta:",
    files_head=["Arquivo", "Função"],
    f_launch="Abre o programa (duplo clique)", f_inst="Instala as bibliotecas (uma vez)",
    f_rest=lambda mac: [
        ["app.py", "Inicia a interface do programa"],
        ["mapara (pasta)", "O código do programa: a interface e o motor que desenha os mapas"],
        ["relief_map.py", "Uso pela linha de comando (opcional)"],
        ["requirements.txt", "Lista das bibliotecas necessárias"],
        ["requirements-flexible.txt", "Lista alternativa de bibliotecas, usada só se as "
         "versões testadas não puderem ser instaladas"],
        ["my_relief (pasta)", "Criada pelo programa na primeira abertura. Coloque aqui seus "
         "próprios arquivos GeoTIFF de elevação (opcional)"],
        ["MANUAL_Mapara.pdf e MANUAL_Mapara_EN.pdf", "Documentação completa do programa, em "
         "português e em inglês"],
        [f"INSTALACAO_{'Mac' if mac else 'Windows'}.pdf e "
         f"INSTALLATION_{'Mac' if mac else 'Windows'}.pdf",
         "Este guia, em português e em inglês"]],
    s3="3. Instalar as bibliotecas",
    lib_mac=["Na pasta Mapara, dê duplo clique em <b>Instalar.command</b>.",
             "Na primeira vez, o macOS bloqueia o arquivo, porque ele não vem da App Store nem "
             "de um desenvolvedor identificado. Libere-o como explica o quadro abaixo e abra-o "
             "de novo.",
             "Uma janela do Terminal mostra o progresso por alguns minutos. Ao final aparece "
             "<i>Done</i>. Pressione Enter para fechar."],
    gate_title="Liberar um arquivo .command (só na primeira vez)",
    gate=["<b>macOS 15 (Sequoia) ou mais recente:</b> feche o aviso, abra <i>Ajustes do "
          "Sistema → Privacidade e Segurança</i>, role até a mensagem sobre o arquivo e clique "
          "em <b>Abrir Mesmo Assim</b>. Confirme com a senha do Mac e abra o arquivo de novo.",
          "<b>macOS 13 ou 14:</b> clique com o botão direito no arquivo, escolha <b>Abrir</b> e "
          "confirme em <b>Abrir</b>. Se esse botão não aparecer, use o caminho do macOS 15.",
          "Cada arquivo é liberado uma vez: <i>Instalar.command</i> agora e "
          "<i>Mapara.command</i> no passo 4. Depois de uma atualização, um lançador com nome "
          "novo pede a liberação de novo."],
    lib_win=["Na pasta Mapara, dê duplo clique em <b>Instalar.bat</b>.",
             "Se aparecer <i>\"O Windows protegeu o computador\"</i> (SmartScreen), clique em "
             "<b>Mais informações</b> → <b>Executar assim mesmo</b>.",
             "Uma janela preta mostra o progresso por alguns minutos. Ao final aparece "
             "<i>Done</i>. Pressione uma tecla para fechar."],
    fallback=lambda mac: (
        "O instalador tenta primeiro as versões exatas das bibliotecas com que o Mapará foi "
        "testado. Se elas não puderem ser instaladas no seu computador (por exemplo, "
        + ("em um macOS anterior ao 14 com chip Apple ou ao 15 com chip Intel"
           if mac else "com uma versão do Python nova demais")
        + "), ele instala versões compatíveis que existam prontas para o seu computador, "
        "sem compilar nada, e avisa na janela (<i>Installed compatible library versions</i>). "
        "Nesse caso o programa deve funcionar, mas com versões diferentes das testadas."),
    manual_alt=lambda mac: ("Alternativa manual (no " + ("Terminal" if mac else
                            "Prompt de Comando") + "), com o mesmo Python que os "
                            "lançadores usam. Os comandos abaixo usam o 3.13: se o seu for "
                            "outro, como o 3.14, troque o número. Se a pasta Mapara não "
                            "estiver em Documentos, troque "
                            "também o caminho. Primeiro as versões testadas:"),
    manual_alt2="Se esse comando terminar com erro, instale as versões compatíveis:",
    s4="5. Dados de rios, bacias e lagos (opcional, recomendado)",
    data_intro=("O relevo e as fronteiras são baixados automaticamente. Os dados hidrográficos "
                "do HydroSHEDS (rios, bacias e lagos detalhados) são baixados <b>de dentro do "
                "programa</b>, uma única vez, quando você quiser:"),
    data_table=[
        ["Dado", "Para quê", "Onde obter", "Obrigatório?"],
        ["<b>HydroRIVERS</b>", "Rios, com espessura escalonada pela área de drenagem",
         "Botão de download no programa (América do Sul: 95 MB)", "Recomendado"],
        ["<b>HydroBASINS</b>", "Destacar ou escurecer a bacia dos pontos e mostrar a bacia no "
         "mapa de localização", "Botão de download no programa (todos os níveis)", "Opcional"],
        ["<b>HydroLAKES</b>", "Lagos e represas detalhados",
         "Botão de download no programa (arquivo mundial, cerca de 800 MB)", "Opcional"],
        ["Relevo (Copernicus / ETOPO 2022)", "Relevo sombreado",
         "Baixado automaticamente e guardado em disco", "Automático"],
        ["Fronteiras (Natural Earth)", "Estados, países, mapa de localização, grandes lagos",
         "Baixado automaticamente", "Automático"]],
    data_p1=("No programa, abra a aba <b>4 · Data</b>. Para cada dado "
             "aparece se ele já está no computador ou um botão <b>Download</b> com o tamanho do "
             "arquivo. A região (América do Sul por padrão) é escolhida conforme a área do mapa "
             "e pode ser trocada. O download corre em segundo plano (o programa continua "
             "utilizável) e uma barra mostra o andamento, a velocidade e o tempo restante. Se "
             "for interrompido, o próximo download continua de onde parou. Depois o arquivo é "
             "descompactado e preparado para leitura rápida, também com barra de progresso "
             "(para os rios da América do Sul, alguns minutos, só na primeira vez). Os dados "
             "são gratuitos para uso científico, educacional e comercial, desde que a fonte seja "
             "citada. O registro de cada figura já traz a referência. Ao baixá-los você "
             "concorda com a licença do HydroSHEDS."),
    data_p2=("Se um dado estiver ligado mas ainda não tiver sido baixado, o mapa é desenhado "
             "sem ele, com um aviso. Se a rede da sua instituição bloquear o download, baixe "
             "os arquivos à mão em <b>hydrosheds.org</b> (HydroRIVERS, HydroBASINS standard, "
             "HydroLAKES, formato <i>shapefile</i>), descompacte e coloque as pastas dentro da "
             "pasta Mapara. O programa os encontra sozinho. Também é possível deixar o arquivo "
             "zipado na pasta Mapara e clicar em <i>Install</i>, na aba 4 · Data. O "
             "zip é mantido, e se já existir uma pasta sua com o mesmo nome, ela também é "
             "mantida e os dados vão para uma pasta nova ao lado."),
    data_p3=("Se você já usa o programa em outro computador, pode simplesmente copiar essas "
             "pastas de lá, e também a pasta oculta <i>.relief_cache</i>, que guarda o relevo "
             "já baixado."),
    s5="4. Abrir e fechar o programa",
    open_mac=["Dê duplo clique em <b>Mapara.command</b>. Na primeira vez, libere o arquivo como "
              "no quadro do passo 3.",
              "Abre uma janela do Terminal. <b>Deixe-a aberta</b>: é ela que mantém o programa "
              "funcionando.",
              "Alguns segundos depois o navegador abre o endereço <b>http://127.0.0.1:8501</b> "
              "com o programa.",
              "Para <b>fechar</b>: feche a janela do Terminal (confirme <i>Encerrar</i> se o Mac "
              "perguntar)."],
    open_win=["Dê duplo clique em <b>Mapara.bat</b> (se o SmartScreen aparecer: <i>Mais "
              "informações → Executar assim mesmo</i>).",
              "Abre uma janela preta. <b>Deixe-a aberta</b>: é ela que mantém o programa "
              "funcionando.",
              "O programa só aceita conexões vindas deste computador e não precisa receber "
              "conexões de outros computadores. Os downloads de dados usam a internet "
              "normalmente. Por isso o <b>Firewall do Windows</b> em geral não pergunta nada. "
              "Se aparecer uma pergunta sobre permitir o acesso do Python à rede, clique em "
              "<i>Cancelar</i>: o programa funciona do mesmo jeito.",
              "Alguns segundos depois o navegador abre <b>http://127.0.0.1:8501</b> com o "
              "programa.",
              "Para <b>fechar</b>: feche a janela preta."],
    shortcut=("Dica: clique com o botão direito em Mapara.bat → <i>Enviar para → Área de "
              "trabalho (criar atalho)</i> para ter um atalho à mão."),
    refused_title="\"Não é possível acessar esse site\"",
    refused=lambda mac: (
        "Se o navegador mostrar <i>\"127.0.0.1 refused to connect\"</i> "
        "(ERR_CONNECTION_REFUSED), o navegador abriu antes de o programa terminar de iniciar. "
        "Espere 20–30 segundos e recarregue a página. Se continuar, leia a mensagem na "
        + ("janela do Terminal." if mac else "janela preta.")),
    s6="6. Atualizar para uma nova versão",
    upd=lambda mac: [
        "Feche o programa (feche a " + ("janela do Terminal" if mac else "janela preta") + ").",
        "Faça uma cópia de segurança da pasta Mapara.",
        "Abra a nova pasta Mapara, selecione <b>todo o seu conteúdo</b> ("
        + ("Cmd + A" if mac else "Ctrl + A") + ") e copie para <b>dentro</b> da pasta Mapara "
        "antiga, escolhendo <b>Substituir</b> para os arquivos repetidos.",
        "Se a nova versão pedir bibliotecas novas, rode " + ("Instalar.command"
        if mac else "Instalar.bat") + " de novo.",
        "Abra o programa. A versão aparece abaixo do nome, no alto da barra lateral."],
    upd_warn_mac=("<b>Copie o conteúdo, não a pasta.</b> Arrastar a pasta Mapara nova por cima "
                  "da antiga e escolher <i>Substituir</i> faz o Finder trocar a pasta inteira, "
                  "e isso apaga seus estilos, figuras, relevos próprios e dados baixados. Se "
                  "isso acontecer, recupere-os da cópia de segurança."),
    upd_p=("O pacote não contém as pastas onde ficam os seus dados (styles, exports, my_relief, "
           "hydrosheds, .relief_cache), por isso copiar o conteúdo não mexe nelas. Atalhos que "
           "apontavam para o lançador antigo precisam ser recriados. A partir da 0.19, os dados "
           "de rios e lagos que o próprio Mapará baixou (pasta <i>hydrosheds</i>) são guardados "
           "numa cópia compacta. Na primeira abertura, os arquivos completos baixados pelo "
           "programa são substituídos por essa cópia, depois de ela ser conferida, e os lagos "
           "ficam só para as regiões dos seus rios e bacias. Arquivos que você mesmo colocou "
           "fora da pasta <i>hydrosheds</i> são lidos, nunca apagados."),
    s7="7. Problemas comuns",
    prob_head=["Mensagem ou sintoma", "Solução"],
    prob_mac=[
        ["<i>command not found: python3.13</i>", "O Python 3.13 não está instalado. Veja o "
         "passo 1."],
        ["<i>No module named streamlit</i> (ou rasterio, pyogrio...)",
         "As bibliotecas não estão instaladas no Python que o Mapará usa. Rode "
         "Instalar.command (passo 3). Com mais de um Python instalado, Instalar.command e "
         "Mapara.command escolhem a mesma versão testada (3.13 ou 3.12, se houver) e mostram "
         "qual estão usando. Os comandos manuais do passo 3 usam python3.13 pelo mesmo "
         "motivo."],
        ["<i>CERTIFICATE_VERIFY_FAILED</i>", "Falta o passo de certificados: Aplicativos → "
         "Python 3.13 → Install Certificates.command."],
        ["\"não pode ser aberto\" ou \"Apple não pôde verificar\"", "Libere o arquivo em Ajustes "
         "do Sistema → Privacidade e Segurança → Abrir Mesmo Assim (veja o quadro do passo 3)."],
        ["<i>Permission denied</i> ao abrir Mapara.command",
         "No Terminal: <font name='Courier'>cd ~/Documents/Mapara</font> e depois "
         "<font name='Courier'>chmod +x *.command</font>"],
        ["A janela termina com <i>Installed compatible library versions</i>",
         "As versões testadas não servem para este Mac, e foram instaladas versões "
         "compatíveis. O programa deve funcionar. Informe isso se relatar algum problema."],
        ["Página preta, ou o navegador fica carregando sem mostrar o programa",
         "Digite <b>http://127.0.0.1:8501</b> na barra de endereço. Se você tem um favorito "
         "antigo com localhost:8501, troque pelo novo endereço."],
        ["127.0.0.1 refused to connect", "Espere e recarregue. Se persistir, leia a janela do "
         "Terminal."],
        ["Erros ao baixar relevo ou fronteiras numa rede institucional", "A rede pode bloquear "
         "downloads ou exigir proxy. Teste em outra rede ou peça liberação à TI."],
        ["Uma camada não aparece (rios, bacias, lagos)", "Veja a aba <i>4 · Data</i> do "
         "programa. <i>MISSING</i> indica arquivo não encontrado."]],
    prob_win=[
        ["<i>Python was not found</i> ou abre a Microsoft Store", "Instale o Python do "
         "python.org marcando \"Add python.exe to PATH\" (passo 1)."],
        ["<i>No module named streamlit</i> (ou rasterio, pyogrio...)",
         "Rode Instalar.bat (passo 3)."],
        ["O Instalar.bat falha ao instalar <i>rasterio</i> ou <i>pyogrio</i> (\"building "
         "wheel\", \"GDAL\")",
         "Uma causa possível é uma versão do Python nova demais para essas bibliotecas. Não é "
         "preciso desinstalar o Python que já existe. Instale também a versão 3.13 do "
         "python.org (as duas podem conviver) e rode Instalar.bat de novo. Instalar.bat e "
         "Mapara.bat escolhem sozinhos a mesma versão testada (3.13 ou 3.12) quando ela "
         "existe, e mostram qual estão usando."],
        ["\"O Windows protegeu o computador\"", "Mais informações → Executar assim mesmo."],
        ["<i>Smart App Control</i> bloqueou o Instalar.bat ou o Mapara.bat",
         "Desbloqueie o zip (botão direito, Propriedades, Desbloquear) e extraia de novo "
         "numa pasta nova (passo 2). Não apague uma pasta Mapara que você já usa: ela guarda "
         "seus dados, figuras e estilos. Se ainda assim for bloqueado, clique com o botão "
         "direito no arquivo e escolha <b>Executar como administrador</b>, ou peça à TI da "
         "instituição para liberar a pasta Mapara."],
        ["O antivírus bloqueia o .bat", "Peça à TI para liberar a pasta Mapara, ou rode os "
         "comandos manualmente (passo 3)."],
        ["A janela preta abre e fecha imediatamente", "Abra o Prompt de Comando, vá até a pasta "
         "(<font name='Courier'>cd %USERPROFILE%\\Documents\\Mapara</font>) e digite "
         "<font name='Courier'>Mapara.bat</font> para ver a mensagem."],
        ["Página preta, ou o navegador fica carregando sem mostrar o programa",
         "Digite <b>http://127.0.0.1:8501</b> na barra de endereço. Se você tem um favorito "
         "antigo com localhost:8501, troque pelo novo endereço."],
        ["127.0.0.1 refused to connect", "Espere e recarregue. Se persistir, leia a janela "
         "preta."],
        ["Erros ao baixar relevo ou fronteiras numa rede institucional", "A rede pode bloquear "
         "downloads ou exigir proxy. Teste em outra rede ou peça liberação à TI."],
        ["Uma camada não aparece (rios, bacias, lagos)", "Veja a aba <i>4 · Data</i> do "
         "programa. <i>MISSING</i> indica arquivo não encontrado."]],
    help=lambda mac: ("Ao pedir ajuda, copie o texto completo da " + ("janela do Terminal"
                      if mac else "janela preta") + " ou do painel <i>Details</i> do "
                      "programa. A mensagem de erro quase sempre indica a causa."),
)

T["en"] = dict(
    lang="en-GB",
    title=lambda mac: "Installation on macOS" if mac else "Installation on Windows",
    cover=lambda mac: [f"Installation guide for {'macOS' if mac else 'Windows'}",
                       f"version {VERSION}",
                       "Program for distribution maps in fish systematics"],
    before="Before you start",
    before_p1=lambda mac: (
        "Mapará runs on your own computer. You use the program through the browser ("
        + ("Safari, Chrome, Firefox" if mac else "Chrome, Firefox, Edge")
        + "), but <b>your point files are processed only on your computer</b> and are not "
        "sent anywhere. The program uses the internet only to download data layers and, if "
        "you ask for it, river names. The address <b>127.0.0.1</b> means \"this computer\"."),
    before_p2=("Installation is done <b>once</b> per computer: install Python, put the program "
               "folder in place and install the libraries. Then you open the program and, if "
               "you wish, download the river, basin and lake data from inside it."),
    need=lambda mac: [["You will need", ""],
                      ["System", "macOS 13 or later" if mac else "Windows 10 or 11 (64 bit)"],
                      ["Internet", "During installation and the first time you map a new "
                       "region (relief download)"],
                      ["Disk space", "About 2–3 GB (libraries, hydrographic data and relief "
                       "stored on disk). Maps of all of South America add up to about 400 MB "
                       "of ETOPO relief."]],
    need_note="You need to use an account with permission to install programs.",
    have_py=lambda mac: ("<b>If the computer already has Python</b>, check its version. "
                         + ("In Terminal, type <font name='Courier'>python3 --version</font>."
                            if mac else "In Command Prompt, type "
                            "<font name='Courier'>py --version</font>.")
                         + " If it shows 3.13 or 3.14, there is no need to install another: "
                         "go to step 2."
                         + (" Only check that the <i>Install Certificates.command</i> in the "
                            "folder Applications → Python of that version has been run (see "
                            "item 3 below)." if mac else "")),
    s1="1. Install Python",
    py_mac=[f"Open the Python 3.13.17 page ({PY_LINK}) and, in the Files section, download the "
            "<b>macOS installer</b> (<i>python-3.13.17-macos11.pkg</i>). Use 3.13. Mapará also "
            "works with 3.14.",
            "Open the downloaded file (<i>.pkg</i>) and follow the installer with the default "
            "options.",
            "When it finishes, Finder opens the folder <b>Applications → Python 3.13</b>. "
            "Double click <b>Install Certificates.command</b>. A Terminal window opens, works "
            "for a few seconds and ends. <b>Do not skip this step</b>, because without it the "
            "automatic downloads fail.",
            "To check, open <b>Terminal</b> (Cmd + Space, type <i>Terminal</i>, Enter) and type:"],
    py_win=[f"Open the Python 3.13.17 page ({PY_LINK}) and, in the Files section, download the "
            "<b>Windows installer (64-bit)</b> (<i>python-3.13.17-amd64.exe</i>). Use 3.13. "
            "Mapará should also work with 3.14, but this has not been tested yet.",
            "Open the installer. <b>On the first screen, tick the box \"Add python.exe to "
            "PATH\"</b> (it is at the bottom) and only then click <b>Install Now</b>.",
            "If the option <i>Disable path length limit</i> appears at the end, click it "
            "(recommended).",
            "To check, open <b>Command Prompt</b> (Windows key, type <i>cmd</i>, Enter) and type:"],
    py_ok=lambda mac: ("<i>Python 3.13.17</i> (or another 3.13.x) should appear. "
                       + ("If <i>command not found</i> appears, Python 3.13" if mac else
                          "If an error message appears instead of the version, Python 3.13")
                       + " is not installed on this computer yet. Repeat items 1 to 3."),
    attention="Attention",
    store=("If typing <i>python</i> opens the <b>Microsoft Store</b>, the python.org version of "
           "Python was not installed or the box \"Add python.exe to PATH\" was not ticked. Run "
           "the installer again and tick the box. You can also turn off the Store shortcut in "
           "<i>Settings → Apps → Advanced app settings → App execution aliases</i>."),
    s2="2. Put the program folder in place",
    already_mac=("If you have already unzipped the file, just check that the Mapara folder is in a "
                 "fixed place, outside Downloads, and go to step 3."),
    already_win=("If you have already extracted the zip without ticking Unblock, delete the Mapara "
                 "folder and do this step again from the start."),
    place_mac=[f"Double click the file <b>Mapara_mac_v{VERSION}.zip</b>. The Mac creates the "
               "folder <b>Mapara</b>.",
               "Move this folder to <b>Documents</b> (or another fixed location). Avoid the "
               "Downloads folder. If iCloud Drive on your Mac syncs the Desktop and Documents "
               "folders, use another folder, for example your home folder."],
    place_win=[f"Before extracting, right click <b>Mapara_windows_v{VERSION}.zip</b>, choose "
               "<b>Properties</b>, tick <b>Unblock</b> at the bottom of the window and click OK. "
               "This keeps Windows from blocking Mapará's files.",
               f"Right click <b>Mapara_windows_v{VERSION}.zip</b> → <b>Extract All...</b> → "
               "choose <b>Documents</b> → Extract. If OneDrive backs up your Documents folder, "
               "extract to another folder, for example your user folder (C:\\Users\\your "
               "name). Mapará writes several GB inside its own folder, which can fill OneDrive "
               "and lock files while it syncs.",
               "Check that the folder <b>Documents\\Mapara</b> exists with the files inside."],
    zipwarn=("<b>Do not run the program from inside the zip.</b> Windows lets you open a zip as "
             "if it were a folder, but .bat files do not work that way. Always use <i>Extract "
             "All</i> first."),
    contents="Folder contents:",
    files_head=["File", "Function"],
    f_launch="Opens the program (double click)", f_inst="Installs the libraries (once)",
    f_rest=lambda mac: [
        ["app.py", "Starts the program interface"],
        ["mapara (folder)", "The program code: the interface and the engine that draws the maps"],
        ["relief_map.py", "Command line use (optional)"],
        ["requirements.txt", "List of the required libraries"],
        ["requirements-flexible.txt", "Alternative list of libraries, used only if the tested "
         "versions cannot be installed"],
        ["my_relief (folder)", "Created by the program the first time it opens. Put your own "
         "GeoTIFF elevation files here (optional)"],
        ["MANUAL_Mapara.pdf and MANUAL_Mapara_EN.pdf", "Complete documentation of the program, "
         "in Portuguese and in English"],
        [f"INSTALLATION_{'Mac' if mac else 'Windows'}.pdf and "
         f"INSTALACAO_{'Mac' if mac else 'Windows'}.pdf",
         "This guide, in English and in Portuguese"]],
    s3="3. Install the libraries",
    lib_mac=["In the Mapara folder, double click <b>Instalar.command</b>.",
             "The first time, macOS blocks the file, because it does not come from the App "
             "Store or from an identified developer. Allow it as explained in the box below and "
             "open it again.",
             "A Terminal window shows progress for a few minutes. At the end <i>Done</i> appears. "
             "Press Enter to close."],
    gate_title="Allowing a .command file (first time only)",
    gate=["<b>macOS 15 (Sequoia) or later:</b> close the warning, open <i>System Settings → "
          "Privacy &amp; Security</i>, scroll to the message about the file and click <b>Open "
          "Anyway</b>. Confirm with the Mac password and open the file again.",
          "<b>macOS 13 or 14:</b> right click the file, choose <b>Open</b> and confirm with "
          "<b>Open</b>. If that button does not appear, use the macOS 15 route.",
          "Each file is allowed once: <i>Instalar.command</i> now and <i>Mapara.command</i> in "
          "step 4. After an update, a launcher with a new name asks again."],
    lib_win=["In the Mapara folder, double click <b>Instalar.bat</b>.",
             "If <i>\"Windows protected your PC\"</i> (SmartScreen) appears, click <b>More "
             "info</b> → <b>Run anyway</b>.",
             "A black window shows progress for a few minutes. At the end <i>Done</i> appears. "
             "Press any key to close."],
    fallback=lambda mac: (
        "The installer first tries the exact library versions with which Mapará was tested. If "
        "they cannot be installed on your computer (for example, "
        + ("on a macOS older than 14 with an Apple chip, or older than 15 with an Intel chip"
           if mac else "with a Python version that is too new")
        + "), it installs compatible versions that are available ready made for your "
        "computer, without compiling anything, and says so in the window (<i>Installed "
        "compatible library versions</i>). In that case the program should work, but with "
        "versions different from the tested ones."),
    manual_alt=lambda mac: ("Manual alternative (in " + ("Terminal" if mac else
                            "Command Prompt") + "), with the same Python that the launchers "
                            "use. The commands below use 3.13: if yours is another, such as "
                            "3.14, change the number. If the Mapara folder is not in "
                            "Documents, change the path too. First the tested versions:"),
    manual_alt2="If that command ends with an error, install the compatible versions:",
    s4="5. River, basin and lake data (optional, recommended)",
    data_intro=("Relief and borders are downloaded automatically. The HydroSHEDS hydrographic "
                "data (rivers, basins and detailed lakes) are downloaded <b>from inside the "
                "program</b>, once, whenever you want:"),
    data_table=[
        ["Data", "What it is for", "Where to get it", "Required?"],
        ["<b>HydroRIVERS</b>", "Rivers, with thickness scaled by drainage area",
         "Download button in the program (South America: 95 MB)", "Recommended"],
        ["<b>HydroBASINS</b>", "Highlighting or darkening the basin of the points, and the "
         "basin in the locator map", "Download button in the program (all levels)", "Optional"],
        ["<b>HydroLAKES</b>", "Detailed lakes and reservoirs",
         "Download button in the program (world file, about 800 MB)", "Optional"],
        ["Relief (Copernicus / ETOPO 2022)", "Shaded relief",
         "Downloaded automatically and kept on disk", "Automatic"],
        ["Borders (Natural Earth)", "States, countries, locator map, large lakes",
         "Downloaded automatically", "Automatic"]],
    data_p1=("In the program, open the tab <b>4 · Data</b>. For each dataset "
             "it shows whether it is already on the computer, or a <b>Download</b> button with "
             "the file size. The region (South America by default) is chosen according to the "
             "map area and can be changed. The download runs in the background (the program "
             "remains usable) and a bar shows progress, speed and time left. If it is "
             "interrupted, the next download continues where it stopped. The file is then "
             "unpacked and prepared for fast reading, also with a progress bar (for South "
             "American rivers, a few minutes, only the first time). The data are free for "
             "scientific, educational and commercial use, provided the source is cited. The record "
             "of each figure already gives the reference. By downloading them you agree to the "
             "HydroSHEDS licence."),
    data_p2=("If a dataset is switched on but has not yet been downloaded, the map is drawn "
             "without it, with a notice. If your institution's network blocks the download, "
             "download the files by hand from <b>hydrosheds.org</b> (HydroRIVERS, HydroBASINS "
             "standard, HydroLAKES, <i>shapefile</i> format), unzip them and put the folders "
             "inside the Mapara folder. The program finds them by itself. You can also leave "
             "the zipped file in the Mapara folder and click <i>Install</i> in the 4 · Data "
             "tab. The zip is kept, and if a folder of yours with the same name already "
             "exists, it is kept too and the data go to a new folder next to it."),
    data_p3=("If you already use the program on another computer, you can simply copy those "
             "folders from there, and also the hidden folder <i>.relief_cache</i>, which keeps "
             "the relief already downloaded."),
    s5="4. Open and close the program",
    open_mac=["Double click <b>Mapara.command</b>. The first time, allow the file as in the box "
              "of step 3.",
              "A Terminal window opens. <b>Leave it open</b>, because it keeps the program "
              "running.",
              "A few seconds later the browser opens the address <b>http://127.0.0.1:8501</b> "
              "with the program.",
              "To <b>close</b>, close the Terminal window (confirm <i>Terminate</i> if the Mac "
              "asks)."],
    open_win=["Double click <b>Mapara.bat</b> (if SmartScreen appears: <i>More info → Run "
              "anyway</i>).",
              "A black window opens. <b>Leave it open</b>, because it keeps the program running.",
              "The program accepts connections only from this computer and does not need "
              "incoming connections from other computers. Data downloads use the internet "
              "normally. That is why <b>Windows Firewall</b> usually asks nothing. If a question "
              "appears about allowing Python to access the network, click <i>Cancel</i>. The "
              "program works the same way.",
              "A few seconds later the browser opens <b>http://127.0.0.1:8501</b> with the "
              "program.",
              "To <b>close</b>, close the black window."],
    shortcut=("Tip: right click Mapara.bat → <i>Send to → Desktop (create shortcut)</i> to have "
              "a shortcut at hand."),
    refused_title="\"This site can't be reached\"",
    refused=lambda mac: (
        "If the browser shows <i>\"127.0.0.1 refused to connect\"</i> (ERR_CONNECTION_REFUSED), "
        "the browser opened before the program finished starting. Wait 20–30 seconds and "
        "reload the page. If it continues, read the message in the "
        + ("Terminal window." if mac else "black window.")),
    s6="6. Update to a new version",
    upd=lambda mac: [
        "Close the program (close the " + ("Terminal window" if mac else "black window") + ").",
        "Back up the Mapara folder.",
        "Open the new Mapara folder, select <b>all of its contents</b> ("
        + ("Cmd + A" if mac else "Ctrl + A") + ") and copy them <b>into</b> the old Mapara "
        "folder, choosing <b>Replace</b> for repeated files.",
        "If the new version asks for new libraries, run " + ("Instalar.command" if mac
        else "Instalar.bat") + " again.",
        "Open the program. The version appears below the name, at the top of the sidebar."],
    upd_warn_mac=("<b>Copy the contents, not the folder.</b> Dragging the new Mapara folder onto "
                  "the old one and choosing <i>Replace</i> makes Finder swap the whole folder, "
                  "and that deletes your styles, figures, own relief files and downloaded data. "
                  "If that happens, recover them from the backup."),
    upd_p=("The package does not contain the folders that hold your data (styles, exports, "
           "my_relief, hydrosheds, .relief_cache), so copying the contents does not touch them. "
           "Shortcuts that pointed to the old launcher must be created again. From 0.19 on, the "
           "river and lake data that Mapará itself downloaded (the <i>hydrosheds</i> folder) are "
           "kept in a compact copy. On first opening, the full files downloaded by the program "
           "are replaced by that copy after it is verified, and lakes are kept only for the "
           "regions of your rivers and basins. Files that you placed yourself outside the "
           "<i>hydrosheds</i> folder are read, never deleted."),
    s7="7. Common problems",
    prob_head=["Message or symptom", "Solution"],
    prob_mac=[
        ["<i>command not found: python3.13</i>", "Python 3.13 is not installed. See step 1."],
        ["<i>No module named streamlit</i> (or rasterio, pyogrio...)",
         "The libraries are not installed in the Python that Mapará uses. Run "
         "Instalar.command (step 3). With more than one Python installed, Instalar.command and "
         "Mapara.command choose the same tested version (3.13 or 3.12, if present) and show "
         "which one they are using. The manual commands in step 3 use python3.13 for the same "
         "reason."],
        ["<i>CERTIFICATE_VERIFY_FAILED</i>", "The certificates step is missing: Applications → "
         "Python 3.13 → Install Certificates.command."],
        ["\"cannot be opened\" or \"Apple could not verify\"", "Allow the file in System "
         "Settings → Privacy &amp; Security → Open Anyway (see the box in step 3)."],
        ["<i>Permission denied</i> when opening Mapara.command",
         "In Terminal: <font name='Courier'>cd ~/Documents/Mapara</font> and then "
         "<font name='Courier'>chmod +x *.command</font>"],
        ["The window ends with <i>Installed compatible library versions</i>",
         "The tested versions do not fit this Mac, so compatible versions were installed. The "
         "program should work. Mention it if you report a problem."],
        ["A black page, or the browser keeps loading without showing the program",
         "Type <b>http://127.0.0.1:8501</b> in the address bar. If you have an old bookmark "
         "with localhost:8501, replace it with the new address."],
        ["127.0.0.1 refused to connect", "Wait and reload. If it persists, read the Terminal "
         "window."],
        ["Errors downloading relief or borders on an institutional network", "The network may "
         "block downloads or require a proxy. Try another network or ask IT for permission."],
        ["A layer does not appear (rivers, basins, lakes)", "See the <i>4 · Data</i> tab "
         "in the program. <i>MISSING</i> means the file was not found."]],
    prob_win=[
        ["<i>Python was not found</i> or it opens the Microsoft Store", "Install Python from "
         "python.org, ticking \"Add python.exe to PATH\" (step 1)."],
        ["<i>No module named streamlit</i> (or rasterio, pyogrio...)",
         "Run Instalar.bat (step 3)."],
        ["Instalar.bat fails installing <i>rasterio</i> or <i>pyogrio</i> (\"building wheel\", "
         "\"GDAL\")",
         "One possible cause is a Python version that is too new for these libraries. You do "
         "not need to uninstall the Python you already have. Also install version 3.13 from "
         "python.org (the two can coexist) and run Instalar.bat again. Instalar.bat and "
         "Mapara.bat choose by themselves the same tested version (3.13 or 3.12) when it "
         "exists, and show which one they are using."],
        ["\"Windows protected your PC\"", "More info → Run anyway."],
        ["<i>Smart App Control</i> blocked Instalar.bat or Mapara.bat",
         "Unblock the zip (right click, Properties, Unblock) and extract it again into a new "
         "folder (step 2). Do not delete a Mapara folder you already use: it holds your "
         "data, figures and styles. If it is still blocked, right click the file and choose "
         "<b>Run as administrator</b>, or ask your institution's IT to allow the Mapara "
         "folder."],
        ["The antivirus blocks the .bat", "Ask IT to allow the Mapara folder, or run the "
         "commands manually (step 3)."],
        ["The black window opens and closes immediately", "Open Command Prompt, go to the "
         "folder (<font name='Courier'>cd %USERPROFILE%\\Documents\\Mapara</font>) and type "
         "<font name='Courier'>Mapara.bat</font> to see the message."],
        ["A black page, or the browser keeps loading without showing the program",
         "Type <b>http://127.0.0.1:8501</b> in the address bar. If you have an old bookmark "
         "with localhost:8501, replace it with the new address."],
        ["127.0.0.1 refused to connect", "Wait and reload. If it persists, read the black "
         "window."],
        ["Errors downloading relief or borders on an institutional network", "The network may "
         "block downloads or require a proxy. Try another network or ask IT for permission."],
        ["A layer does not appear (rivers, basins, lakes)", "See the <i>4 · Data</i> tab "
         "in the program. <i>MISSING</i> means the file was not found."]],
    help=lambda mac: ("When asking for help, copy the full text of the " + ("Terminal window"
                      if mac else "black window") + " or of the program's <i>Details</i> "
                      "panel. The error message almost always points to the cause."),
)


# ------------------------------------------------------------------ assembly
def install_story(osname, lang):
    t, mac = T[lang], osname == "mac"
    launcher, installer = ("Mapara.command", "Instalar.command") if mac else \
        ("Mapara.bat", "Instalar.bat")
    pyc = "python3.13" if mac else "py -3.13"
    s = cover(t["cover"](mac)) + [PageBreak()]
    s += [H1(t["before"]), P(t["before_p1"](mac)), P(t["before_p2"]),
          table(t["need"](mac), [4.5, 11.9], header=True), P(t["need_note"])]
    s += [H1(t["s1"]), P(t["have_py"](mac)), bullets(t["py_mac"] if mac else t["py_win"]),
          code("python3.13 --version" if mac else "py -3.13 --version"),
          P(t["py_ok"](mac))]
    if not mac:
        s.append(box([t["store"]], WARN, t["attention"]))
    s += [H1(t["s2"]), P(t["already_mac"] if mac else t["already_win"]),
          bullets(t["place_mac"] if mac else t["place_win"])]
    if not mac:
        s.append(box([t["zipwarn"]], WARN, t["attention"]))
    s += [KeepTogether([P(t["contents"])] +       # one level of KeepTogether only
          table([t["files_head"], [launcher, t["f_launch"]], [installer, t["f_inst"]]]
                + t["f_rest"](mac), [5.5, 10.9])._content)]
    s += [H1(t["s3"]), bullets(t["lib_mac"] if mac else t["lib_win"])]
    if mac:
        s.append(box(t["gate"], NOTE, t["gate_title"]))
    s += [P(t["fallback"](mac)),
          KeepTogether([P(t["manual_alt"](mac)),
                        code(("cd ~/Documents/Mapara\n" if mac else
                              "cd %USERPROFILE%\\Documents\\Mapara\n") + pyc
                             + " -m pip install --only-binary :all: -r requirements.txt"),
                        P(t["manual_alt2"]),
                        code(pyc + " -m pip install --only-binary :all: "
                             "-r requirements-flexible.txt")])]
    s.append(KeepTogether([H1(t["s5"]), bullets(t["open_mac"] if mac else t["open_win"])]))
    if not mac:
        s.append(P(t["shortcut"]))
    s.append(box([t["refused"](mac)], NOTE, t["refused_title"]))
    s += [H1(t["s4"]), P(t["data_intro"]), table(t["data_table"], [3.0, 4.0, 6.3, 3.1]),
          KeepTogether([P(t["data_p1"])]), P(t["data_p2"]), P(t["data_p3"])]
    s.append(KeepTogether([H1(t["s6"]), bullets(t["upd"](mac))]))
    if mac:
        s.append(box([t["upd_warn_mac"]], WARN, t["attention"]))
    s.append(P(t["upd_p"]))
    s += [KeepTogether([H1(t["s7"]),
                        table([t["prob_head"]] + (t["prob_mac"] if mac else t["prob_win"]),
                              [6.4, 10.0]),
                        P(t["help"](mac))])]
    return s


if __name__ == "__main__":
    for osname, suffix in (("mac", "Mac"), ("win", "Windows")):
        for lang, stem in (("pt", "INSTALACAO"), ("en", "INSTALLATION")):
            path = OUT / f"{stem}_{suffix}.pdf"
            build(path, T[lang]["title"](osname == "mac"), install_story(osname, lang),
                  T[lang]["lang"])
            print("wrote", path.relative_to(ROOT))
    sys.exit(0)
