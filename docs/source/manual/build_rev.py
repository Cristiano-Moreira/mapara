import subprocess, re, html
from weasyprint import HTML
import edition

# ---- image widths (pt) as placed in the author's revised layout (img/widths.json)
import json
W = {int(k): v for k, v in json.load(open("img/widths.json")).items()}

def figpair(num, a, b, caption, w=140):
    return (f'<figure class="inrow" style="width:{2*w+12}pt"><div class="pair">'
            f'<img src="img/{a}.png" style="width:{w}pt"><img src="img/{b}.png" style="width:{w}pt"></div>'
            f'<figcaption><b>Figura {num}.</b> {caption}</figcaption></figure>')

def img(n, cls=""):
    if isinstance(n, str):
        return f'<img src="img/{n}.png" style="width:100%" class="{cls}">'
    import os
    ext = "jpg" if os.path.exists(f"img/i-{n:03d}.jpg") else "png"
    return f'<img src="img/i-{n:03d}.{ext}" style="width:100%" class="{cls}">'

def fig(num, n, caption, kind="wide", width=None):
    w = width or W[n]
    return (f'<figure class="{kind}" style="width:{w:.0f}pt">{img(n)}'
            f'<figcaption><b>Figura {num}.</b> {caption}</figcaption></figure>')

def box(t): return f'<div class="callout">{t}</div>'

SECTIONS = []   # (id, title)
def sec(id_, title, body):
    SECTIONS.append((id_, title))
    return f'<section><h1 id="{id_}">{title}</h1>{body}</section>'

P = []
# ------------------------------------------------------------------ p3
P.append(sec("s3", "Como usar este manual", """
<p>O Mapará produz mapas de distribuição a partir de registros georreferenciados, com relevo, hidrografia e elementos de composição. Foi pensado para a sistemática de peixes neotropicais, mas pode representar outros grupos taxonômicos. Não é necessário ter experiência prévia em sistemas de informação geográfica (SIG).</p>
<p>Este manual usa a versão @VERSION@ como referência. Os nomes dos controles estão em inglês, como na interface. As capturas mostram configurações ilustrativas. Os valores e a disponibilidade de dados podem variar no seu computador.</p>
<h2>Escolha seu caminho</h2>
<ul>
<li><b>Primeiro uso:</b> conclua a instalação e siga “Seu primeiro mapa”.</li>
<li><b>Seus próprios dados:</b> consulte “Arquivos de pontos” e “Coordenadas e CSV”.</li>
<li><b>Uma tarefa específica:</b> use as receitas ou o sumário clicável.</li>
<li><b>Preparação para publicação:</b> confira exportação, registro, créditos e limitações.</li>
</ul>
<h2>Instalar, abrir e atualizar</h2>
<ol>
<li>Siga o guia <b>INSTALACAO_Mac.pdf</b> ou <b>INSTALACAO_Windows.pdf</b> que acompanha o programa. Python 3.13 é a versão recomendada nos guias de referência.</li>
<li>Descompacte a pasta <b>Mapara</b> em um local fixo, como Documentos. Execute <b>Instalar.command</b> no Mac ou <b>Instalar.bat</b> no Windows e confirme que a instalação terminou.</li>
<li>Abra <b>Mapara.command</b> ou <b>Mapara.bat</b>. Mantenha aberta a janela do Terminal ou do Prompt de Comando enquanto usa o programa.</li>
<li>Para atualizar, feche o Mapará, faça uma cópia de segurança dos seus trabalhos e copie o conteúdo da nova pasta Mapara (não a pasta inteira) sobre a instalação anterior. Execute o instalador novamente para conferir as dependências.</li>
</ol>
<p>O navegador é a interface de um programa executado no seu computador. Os arquivos de pontos são processados localmente. A internet é usada para obter camadas e, quando solicitado, nomes de rios. Guarde projetos e figuras importantes também fora da pasta de trabalho do programa.</p>
"""))
# ------------------------------------------------------------------ p4
P.append(sec("s4", "Seu primeiro mapa", f"""
<p>Use o exemplo para conhecer o caminho entre os registros e a figura. A primeira execução demora mais, por causa dos downloads.</p>
{fig(1, 2, "Tela de boas-vindas. Os exemplos permitem explorar o programa antes de abrir seus próprios dados.", "wide")}
<ol>
<li>Clique em <b>Try with example data</b>. O Mapará abre os registros de <i>Thayeria tapajonica</i>. Há também um exemplo com duas espécies.</li>
<li>Espere a pré-visualização. Se houver avisos de camadas ausentes, leia-os: é possível continuar sem essas camadas ou baixá-las pelos botões indicados.</li>
<li>Abra <b>Points table</b> e confira os registros. A coluna <b>Check</b> destaca situações que merecem revisão.</li>
<li>Em <b>2 · Map</b>, ajuste relevo e água. Em <b>3 · Layout</b>, ajuste legenda, coordenadas, escala e mapa de localização. Com <b>Live preview</b> desligado, clique em <b>Redraw now</b> para ver as mudanças.</li>
<li>Em <b>Export</b>, escolha a largura, o formato e o DPI. Para explorar, experimente PNG, 17 cm e 600 dpi. Clique em <b>Create file</b> e aguarde a confirmação.</li>
<li>Confira a figura e o registro. Use <b>Save project</b> para baixar o arquivo <b>.mapara</b> e preservar o trabalho editável.</li>
</ol>
{box("Ao terminar, você deve ter três itens distintos: a figura para usar no trabalho, o registro que documenta sua produção e o projeto para continuar editando.")}
"""))
# ------------------------------------------------------------------ p5
P.append(sec("s5", "Conheça a janela", f"""
{fig(2, 4, "Janela com o exemplo carregado: controles na barra lateral e pré-visualização na área principal.", "wide")}
<table class="t2"><colgroup><col style="width:30%"><col></colgroup>
<tr><th>Onde</th><th>Para que serve</th></tr>
<tr><td>Style</td><td>Aplicar ou salvar uma aparência. Reset restaura os padrões (veja “Estilos para outros mapas”).</td></tr>
<tr><td>Save project / Open project</td><td>Guardar ou abrir um trabalho com seus dados e configurações.</td></tr>
<tr><td>Advanced settings</td><td>Exibir ajustes adicionais. Esconder os controles não desfaz os valores escolhidos.</td></tr>
<tr><td>1 · Points</td><td>Abrir arquivos, agrupar registros e escolher a representação dos táxons.</td></tr>
<tr><td>2 · Map</td><td>Definir a área e as camadas de fundo.</td></tr>
<tr><td>3 · Layout</td><td>Compor legenda, moldura, coordenadas, escala e mapa de localização.</td></tr>
<tr><td>4 · Data</td><td>Baixar rios, bacias e lagos e ver o espaço usado no disco.</td></tr>
<tr><td>Preview / Points table / Export</td><td>Examinar o mapa, conferir os registros e criar os arquivos finais.</td></tr>
</table>
<p>As seções da barra lateral abrem e fecham. Seus títulos resumem a configuração atual, como <b>Relief · regional</b>. Muitos controles têm uma explicação no símbolo <b>?</b>. Mais opções de aparência, como cores, espessuras, fontes e tamanhos, ficam em <b>Advanced settings</b>, acima das abas.</p>
"""))
# ------------------------------------------------------------------ p6
P.append(sec("s6", "Arquivos de pontos", f"""
{fig(3, 6, "Files: carregamento de dados e resumo da leitura.", "side")}
<p>Em <b>1 · Points → Files</b>, arraste arquivos <b>KML</b>, <b>KMZ</b> ou <b>CSV</b> para a caixa de envio. Também é possível selecionar arquivos usados anteriormente em <b>reuse files added before</b>.</p>
<p>Cada arquivo aparece com um resumo do número de pontos, localidades-tipo, gêneros e espécies reconhecidos. Confira esse resumo antes de ajustar o mapa.</p>
<p>Abra <b>Columns</b> se o programa tiver associado uma informação à coluna errada. Você informa quais campos contêm longitude, latitude, gênero, espécie, status de tipo e nome do ponto. O arquivo original não é modificado.</p>
<p>Você pode reunir vários arquivos no mesmo mapa, e o programa não impõe um limite fixo de arquivos. O envio aceita até <b>200 MB por arquivo</b>, e a capacidade prática depende do conteúdo dos arquivos e da memória disponível. Em geral, milhares de pontos funcionam bem. Com dezenas de milhares, o desenho e a tabela de pontos ficam mais lentos.</p>
<p>Cada arquivo de pontos enviado é copiado para a pasta <b>.uploads</b>, dentro da pasta do Mapará, e aparece depois em <b>reuse files added before</b>. As cópias ficam no computador e não são enviadas a lugar nenhum. Para apagá-las, feche o Mapará e apague os arquivos dessa pasta. No Mac ela fica oculta no Finder, e Command+Shift+ponto mostra as pastas ocultas. Antes de copiar a pasta do Mapará para outra pessoa, apague o conteúdo de .uploads e o arquivo .last_session.json, que guarda os nomes dos táxons da última sessão.</p>
<p class="note">Se editar o CSV à mão, prefira o formato com espaços (47 34 48 W), que dispensa aspas. A aspa ASCII (") dos segundos exige tratamento especial dentro de um CSV, e o Excel faz isso sozinho ao salvar.</p>
<h2>KML e KMZ</h2>
<p>Além do nome e da pasta do marcador, o Mapará pode ler campos de <b>ExtendedData</b> e informações estruturadas na descrição: linhas como <b>Taxon:</b> <i>Hoplias lacerdae</i> e <b>Type status:</b> Holotype, ou tabelas. Quando reconhecidos, esses campos ficam disponíveis em Columns.</p>
<h2>Um arquivo não precisa representar uma espécie</h2>
<p>O significado das entradas depende de <b>Group by</b>. Agrupar por arquivo mantém cada arquivo como uma entrada da legenda. Agrupar por gênero ou espécie reúne registros por esses nomes. Um registro presente em dois arquivos pode entrar duas vezes. Confira posições repetidas na tabela.</p>
"""))
# ------------------------------------------------------------------ p7
P.append(sec("s7", "Coordenadas e CSV", """
<p>Organize uma linha por registro. Longitude e latitude precisam estar em colunas separadas, em graus geográficos, no sistema de referência WGS 84. Coordenadas UTM em metros não devem ser coladas nessas colunas. Converta-as antes de importar os pontos.</p>
<table class="t4"><tr><th>Species</th><th>Longitude</th><th>Latitude</th><th>Name</th></tr>
<tr><td>Taxon A</td><td>-47.5800</td><td>-3.7528</td><td>Localidade 1</td></tr>
<tr><td>Taxon A</td><td>-47.6200</td><td>-3.8100</td><td>Localidade 2</td></tr></table>
<p class="note">Exemplo fictício de estrutura, não de ocorrências biológicas. Longitude e latitude são indispensáveis para posicionar o ponto. Species identifica o grupo quando você agrupa por espécie, e Name é opcional. Use Columns para conferir as associações.</p>
<ul>
<li>No Excel ou programa equivalente, use Salvar como CSV. Mudar apenas a extensão de .xlsx não converte o arquivo. Prefira UTF-8 para conservar acentos.</li>
<li>Se usar vírgula decimal, confira também o separador dos campos. Um CSV separado por ponto e vírgula evita confundir a vírgula do número com a divisão entre colunas.</li>
<li>Para nomes completos, como <i>Thayeria tapajonica</i>, indique em Columns que a coluna contém o nome completo. Se o gênero estiver separado do epíteto, escolha a opção correspondente.</li>
</ul>
<h2>Formatos de coordenadas</h2>
<table class="t2"><colgroup><col style="width:42%"><col></colgroup>
<tr><th>Formato</th><th>Exemplo de longitude oeste</th></tr>
<tr><td>Graus decimais</td><td>-47.58 ou -47,58</td></tr>
<tr><td>Graus, minutos e segundos</td><td>47°34′48″W ou 47 34 48 W</td></tr>
<tr><td>Graus e minutos decimais</td><td>47 34.8 W</td></tr>
<tr><td>Com letras d, m e s</td><td>47d34m48sW</td></tr></table>
<p>Cada coordenada deve ficar inteira em uma célula. Indique o hemisfério por letra ou sinal: oeste e sul são negativos. Sem indicação, o valor é interpretado como leste ou norte. São aceitos N, S, E e W, e também L (leste) e O (oeste). O é sempre oeste, mesmo em arquivos em alemão, em que O indica leste (Ost). Minutos podem ser marcados com ', ’, ´ ou ‘, e segundos com ", '', ’’ ou ´´. Minutos e segundos devem ser menores que 60. Dois-pontos, como 47:34:48, não são aceitos.</p>
<p><b>Linhas recusadas.</b> Uma linha fica fora do mapa quando o programa não consegue interpretar a coordenada de forma inequívoca. Os casos são:</p>
<ul class="compact">
<li>célula vazia ou que não é número (<i style="white-space:nowrap">s/d</i>)</li>
<li>minutos ou segundos de 60 ou mais</li>
<li>letra de hemisfério do eixo errado (W na latitude) ou em conflito com o sinal (<i>-47 E</i>)</li>
<li>números a mais</li>
<li>segundos sem minutos, como 22°30"S</li>
<li>valores além de ±90 (latitude) ou ±180 (longitude)</li>
<li>linha do CSV com mais campos que o cabeçalho, em geral por uma vírgula a mais num texto sem aspas (<i>rio X, afluente</i>)</li>
</ul>
<p>Os avisos sob o mapa mostram arquivo, número da linha e motivo. Corrija o original e importe de novo.</p>
"""))
# ------------------------------------------------------------------ p8
P.append(sec("s8", "Agrupar e filtrar", f"""
{fig(4, 8, "Grouping: escolha do agrupamento e filtros.", "side")}
<h2 class="first">Group by</h2>
<ul>
<li><b>file:</b> uma entrada por arquivo.</li>
<li><b>genus:</b> reúne os registros pelo gênero.</li>
<li><b>species:</b> reúne os registros pela espécie.</li>
</ul>
<p>Use <b>Show only these genera</b> e <b>Show only these species</b> para selecionar os grupos que quer mostrar. Os filtros não apagam o arquivo original.</p>
<p>Ao agrupar por espécie, <b>Colour by genus, symbol by species</b> (símbolos em dois níveis) usa uma cor por gênero e diferencia as espécies por símbolos.</p>
{box("As cores e os símbolos automáticos seguem a posição do táxon entre todos os táxons dos arquivos abertos. Filtrar ou desmarcar registros não muda a aparência dos demais. Escolhas manuais acompanham o nome.")}
<h2>Confira o que cada nome significa</h2>
<p>Para o programa, <i>Thayeria tapajonica</i>, <i>T. tapajonica</i> e outra grafia são nomes diferentes. Padronize a identificação na base quando quiser reuni-los.</p>
<p>O sublinhado é lido como espaço: <i>Gobio_gobio</i> é o mesmo que <i>Gobio gobio</i>. Abreviações como sp, cf. e aff. aparecem como estão no arquivo e podem ser editadas no texto da legenda.</p>
<h2>Um arquivo com diferentes espécies</h2>
<p>Abra o CSV, confira em Columns o campo de espécie, selecione <b>species</b> em Group by e examine a legenda e a tabela. Se todas as linhas ficarem em um único grupo inesperado, revise a coluna escolhida antes de mudar cores e símbolos.</p>
"""))
# ------------------------------------------------------------------ p9
P.append(sec("s9", "Aparência dos táxons", f"""
{fig(5, 10, "Taxa: cor, símbolo e tamanho de um táxon e cores padrão.", "side")}
<p>Em <b>Taxa</b>, ajuste o nome exibido, a cor, o símbolo e o tamanho de cada entrada. Clique no quadrado colorido para abrir a paleta. <b>Custom colour</b> permite escolher outra cor. Os botões <b>Smaller</b> e <b>Larger</b>, abaixo da lista, mudam o tamanho de todos os táxons do mapa atual, mantendo as diferenças entre eles. Táxons excluídos por filtros não são alterados.</p>
<p>As opções <b>colour-blind safe</b> e <b>greyscale</b> definem as cores automáticas. A primeira favorece a distinção entre cores e a segunda usa tons de cinza. A paleta colorida tem oito cores e a de tons de cinza tem quatro. Assim, até <b>8 táxons</b> (4 em tons de cinza) recebem cores diferentes. Isso não garante boa distinção visual, pois símbolos pequenos, fundos coloridos, pontos sobrepostos e diferenças na visão de cores podem dificultar a leitura. Acima desses limites, as cores se repetem, então combine cores e símbolos e confira a figura no tamanho final.</p>
<p>Mudar a paleta afeta os táxons que ainda usam cores automáticas. <b>Clear hand-picked colours</b> remove as cores escolhidas manualmente, fazendo essas entradas voltarem à paleta.</p>
<h2>O que é lembrado</h2>
<ul>
<li>Cor, símbolo e tamanho escolhidos manualmente ficam associados ao <b>nome do grupo</b>. Ao reencontrar o mesmo nome, o programa pode reutilizar essas escolhas.</li>
<li>Agrupando por espécie, a escolha acompanha a espécie. Por gênero, acompanha o gênero. Por arquivo, acompanha a entrada correspondente ao arquivo.</li>
<li>O nome mostrado na legenda é guardado separadamente. Uma abreviação gráfica não une grupos com identificações diferentes.</li>
<li><b>Reset</b>, em Style, apaga as cores, os símbolos e os tamanhos escolhidos à mão. Os nomes mostrados na legenda são mantidos. Estilos e projetos salvos também podem guardar essas escolhas.</li>
</ul>
{box("Mapas feitos com os mesmos arquivos mantêm as mesmas cores e símbolos. Abrir ou retirar arquivos muda a posição dos táxons. Para manter a aparência entre trabalhos diferentes, escolha manualmente as cores dos táxons principais. Projetos salvos em versões anteriores abrem com as cores e os símbolos que tinham.")}
"""))
# ------------------------------------------------------------------ p10
P.append(sec("s10", "Localidades-tipo e nomes", f"""
{fig(6, 12, "Type locality e Point names.", "side")}
<p>A estrela é um recurso gráfico para destacar localidades associadas aos tipos. O reconhecimento automático considera status como <b>holótipo, lectótipo, neótipo e síntipo</b>, em português ou inglês. Parátipos e paralectótipos não recebem estrela automaticamente.</p>
<p>O status pode estar em campos como <b>type</b>, <b>type status</b>, <b>typeStatus</b>, <b>type_category</b>, <b>status</b> ou <b>tipo</b>. Confira em Columns qual campo foi utilizado.</p>
<p>Em <b>Type locality</b>, altere o texto da legenda e o tamanho relativo da estrela. A estrela entra na legenda sempre que houver uma no mapa. Com um único táxon, escolha <b>Legend → Show: always</b> para a legenda aparecer. Em <b>Point names</b>, escolha mostrar nomes de todos os pontos, somente dos destacados ou de nenhum.</p>
<p>Em mapas com muitos registros, mostrar o nome de todos os pontos costuma produzir nomes sobrepostos e ilegíveis. Nesses casos, mostre só os nomes das localidades-tipo, ou nenhum, e identifique os demais registros na legenda da figura ou numa tabela do material examinado.</p>
<p>Em escalas pequenas, um ponto pode ficar escondido sob a estrela de uma localidade-tipo próxima. O Mapará avisa quando isso acontece. Para ver os dois, marque <b>Draw points over the stars</b>: o símbolo do táxon é desenhado sobre a estrela, sem deslocar nenhum ponto.</p>
<h2>Símbolo e status de tipo são distintos</h2>
<p>Na tabela, a coluna <b>Type locality</b> permite marcar ou desmarcar a estrela. Essa edição não transforma um exemplar em tipo nem altera o status de tipo original. O CSV exportado conserva o status e a escolha da estrela em colunas separadas.</p>
<p>Ao reimportar um CSV exportado pelo Mapará, a coluna da estrela preserva a escolha gráfica.</p>
"""))
# ------------------------------------------------------------------ p11
P.append(sec("s11", "Conferir a tabela de pontos", f"""
{fig(7, 14, "Points table: cada linha representa um registro, e as colunas editáveis controlam sua apresentação.", "wide", width=330)}
<table class="t2"><colgroup><col style="width:30%"><col></colgroup>
<tr><th>Controle</th><th>Efeito</th></tr>
<tr><td>Include</td><td>Inclui ou exclui o registro deste mapa.</td></tr>
<tr><td>Type locality</td><td>Marca ou desmarca a estrela.</td></tr>
<tr><td>Name</td><td>Edita o nome mostrado para o ponto.</td></tr>
<tr><td>Search / filtro de táxon</td><td>Ajuda a localizar registros na tabela.</td></tr>
<tr><td>Reset edits</td><td>Descarta as edições da tabela e retorna às informações lidas dos arquivos.</td></tr>
<tr><td>Save a copy: CSV / KML</td><td>Baixa uma cópia dos pontos usados, sem sobrescrever o arquivo original.</td></tr></table>
<p>O CSV exportado leva também todas as colunas do arquivo original, como instituição, número de catálogo e coletor, com o sufixo (original) no nome.</p>
<h2>Interpretar Check</h2>
<p>Os avisos podem envolver nomes parecidos, gênero ou espécie ausentes, posições repetidas, coordenadas 0,0 ou pontos no mar. Eles não bloqueiam o uso dos registros. Coordenadas iguais podem ser legítimas para vários lotes de uma mesma localidade. Um ponto costeiro também pode ser sinalizado por limitações da base cartográfica.</p>
<p>O total incluído não deve ser confundido com o total visível: filtros e limites da moldura podem deixar pontos fora da figura. O registro da exportação discrimina essas situações.</p>
{box("As edições não alteram o CSV ou KML original. Salve o projeto para retomar o trabalho. Use Save a copy quando precisar de uma cópia dos registros.")}
"""))
# ------------------------------------------------------------------ p12
P.append(sec("s12", "Área e relevo", f"""
{fig(8, 16, "Area e Relief com os controles básicos.", "side")}
<p>Em <b>2 · Map → Area</b>, o enquadramento automático usa os pontos e uma margem. Para definir a área manualmente, informe oeste, leste, sul e norte em graus decimais. Confira os sinais: no Brasil, longitude oeste e latitude sul são negativas.</p>
<p><b>Show relief</b> liga o relevo sombreado. Desligado, a figura usa cores planas para terra e mar, mantendo as demais camadas selecionadas.</p>
<p><b>Lowland green extent</b> controla a extensão visual das cores das terras baixas nas paletas relativas. <b>Hillshade strength</b>, nos ajustes avançados, altera o efeito do sombreado.</p>
{box("As cores de uma paleta relativa se adaptam à distribuição das altitudes da área. A mesma cor pode representar altitudes diferentes em mapas diferentes.")}
<table class="t2 clear"><colgroup><col style="width:22%"><col></colgroup>
<tr><th>Paleta</th><th>Uso e interpretação</th></tr>
<tr><td>regional</td><td>Verde, creme e castanho, com ajuste relativo à distribuição das altitudes.</td></tr>
<tr><td>pale</td><td>Paleta relativa mais clara, para dar destaque aos pontos e rios.</td></tr>
<tr><td>continental</td><td>Faixas de altitude fixas e tratamento de batimetria. Útil para visão continental.</td></tr>
<tr><td>greyscale</td><td>Tons de cinza para impressão sem cor.</td></tr></table>
<p>Em <b>Elevation data</b>, escolha Copernicus GLO-90, ETOPO 2022 ou auto. A seleção automática considera a área e a resolução pedida para a exportação. Qualidade máxima e limites de memória também influenciam o processamento. A linha <b>DEM grid</b>, em Details, informa a resolução calculada.</p>
"""))
# ------------------------------------------------------------------ p13
P.append(sec("s13", "Usar seu próprio relevo", f"""
{fig(9, 18, "Relief com Advanced settings: seleção da fonte e dos arquivos próprios.", "side", width=150)}
<ol>
<li>Coloque um <b>GeoTIFF</b> de elevação na pasta <b>my_relief</b>, dentro de Mapara. O programa cria essa pasta na primeira abertura.</li>
<li>Ative <b>Advanced settings</b>. Em <b>2 · Map → Relief</b>, selecione o arquivo no menu <b>Own elevation files</b>. É possível selecionar blocos vizinhos.</li>
<li>Para um arquivo em outro local, use o campo de caminho completo. Confira se a linha de status mostra <i>own-file relief</i>.</li>
</ol>
<p>O arquivo precisa ser um raster de <b>uma banda</b>, com altitudes em metros e sistema de coordenadas informado. Arquivos em UTM ou outros sistemas são convertidos ao serem lidos. Isso vale só para o relevo: as coordenadas dos <b>pontos</b> devem estar em graus, em WGS 84.</p>
<p>Arquivos com várias bandas, como imagens de satélite ou fotografias, são recusados. Valores de 8 bits, poucos valores distintos ou <i>hillshade</i> no nome geram apenas um aviso. O arquivo é usado, porque terrenos baixos e planos podem ter essas características. Se o relevo parecer errado, confira a origem do arquivo ou use o relevo do Mapará.</p>
<h2>Cobertura parcial e falhas</h2>
<p>O arquivo próprio tem prioridade onde há dados. Copernicus ou ETOPO podem completar o restante, com uma transição na borda. O registro informa as fontes e a cobertura. Se o preenchimento falhar, o relevo local é preservado e a área restante fica sem relevo. Confira o aviso e tente redesenhar após resolver a causa.</p>
{box("Ilustração aproximada da amostragem: um mapa de 17 cm a 600 dpi tem cerca de 4 000 pixels de largura. Se o mapa cobre 360 km, cada pixel mede cerca de 90 m, a resolução do Copernicus GLO-90 (o relevo padrão). Se cobre 120 km, cada pixel mede cerca de 30 m. Assim, um arquivo de 30 m pode preservar detalhe adicional em mapas de até algumas centenas de quilômetros de largura, se o processamento mantiver a resolução do arquivo. Em mapas mais largos a diferença tende a desaparecer, e com 8 cm de largura esses valores caem pela metade.")}
"""))
# ------------------------------------------------------------------ p14
P.append(sec("s14", "Rios, lagos e água aberta", f"""
{fig(10, 20, "Water: rios, superfícies de água e limiar de ocorrência.", "side")}
<p><b>Rivers (HydroRIVERS)</b> desenha a rede de rios. <b>River detail</b> regula quantos cursos menores aparecem. A espessura representa a <b>área de drenagem</b>, não a largura medida do canal.</p>
<p>Em <b>Lakes and water surfaces</b>, escolha entre não desenhar superfícies de água, lagos grandes do Natural Earth, lagos detalhados do HydroLAKES ou água aberta do JRC.</p>
<p>O HydroLAKES inclui lagos a partir de 10 ha, mas o limiar de exibição pode omitir os menores na figura. Uma base disponível não significa que todos os seus elementos serão desenhados em qualquer escala.</p>
<p>Água aberta representa superfícies detectadas por satélite, inclusive rios largos, lagos e reservatórios. O limiar em <b>Water at least this % of the time</b> seleciona a frequência de ocorrência de água: valores menores incluem ocorrência menos frequente.</p>
<h2>O que o limiar não significa</h2>
<p>O produto JRC usado nesta versão resume observações do período 1984–2021. A ocorrência é calculada para cada mês do calendário (janeiro, fevereiro e assim por diante), juntando as observações desse mês em todos os anos, como a razão entre detecções de água e observações válidas. Depois se faz a média dos valores mensais. Isso evita que a estação com mais observações sem nuvens, em geral a seca, pese mais no resultado. Ela não é uma contagem direta de dias com água. Limiares como 25% e 75% não definem, por si sós, classes ecológicas de várzea sazonal ou água permanente.</p>
{box("A camada não é um levantamento atual nem uma medição exata da largura dos rios.")}
"""))
# ------------------------------------------------------------------ p14b
P.append(sec("s14b", "Rios pequenos atravessando rios largos e lagos", f"""
<p>O HydroRIVERS foi calculado a partir do relevo, seguindo o caminho que a água faria descendo o terreno. Sobre a superfície de um rio largo ou de um lago, o relevo é plano e não indica direção. Nesses trechos, o curso calculado de cada afluente atravessa a água em linha reta até o canal principal. No mapa, isso aparece como linhas finas, retas e paralelas cruzando o rio, como no baixo Tapajós (Figura 11, à esquerda). Essas linhas não são canais reais, mas fazem parte do HydroRIVERS, e o Mapará as desenha como estão nos dados.</p>
<p>Para mostrar a superfície da água, escolha <b>open water: rivers and lakes (JRC)</b> em <b>Lakes and water surfaces</b>. A água aberta é desenhada por cima dos rios, cobre essas linhas e mostra a superfície de água representada no limiar escolhido, e os afluentes passam a chegar a uma margem visível (Figura 11, à direita). Com relevo Copernicus, o programa pode mostrar um aviso quando encontra possíveis linhas desse tipo e o mapa está sem a água aberta.</p>
<p>A água aberta substitui os lagos do HydroLAKES nesse menu, mas também mostra os lagos. O primeiro uso exige o download dos blocos do JRC para a área do mapa.</p>
{figpair(11, "tapajos_sem_jrc", "tapajos_com_jrc", "Baixo Tapajós sem a água aberta, à esquerda, com os afluentes atravessando o rio em linhas retas até o canal principal, junto à margem esquerda. À direita, o mesmo mapa com a água aberta do JRC.", w=200)}
"""))
# ------------------------------------------------------------------ p15
P.append(sec("s15", "Nomes de rios", f"""
{fig(12, 22, "River names: seleção e ajuste de nomes.", "side")}
<p>Em <b>River names</b>, escolha os rios disponíveis para a área. A lista usa nomes do Natural Earth. <b>Find more river names</b> permite buscar nomes adicionais no OpenStreetMap, quando necessário.</p>
<ul>
<li><b>Before the name:</b> escolhe um prefixo, como Rio ou R., ou nenhum.</li>
<li><b>Text:</b> permite ajustar o nome exibido.</li>
<li><b>Position along the river:</b> auto procura uma posição adequada, e a porcentagem permite deslocar o texto ao longo do curso.</li>
<li><b>Side:</b> muda o lado do traçado em que o nome aparece.</li>
<li><b>Letter spacing / Word spacing:</b> ajustam os espaços entre letras e palavras.</li>
</ul>
<p>Ajuste tamanho, cor e itálico de forma consistente entre os rios. Confira os nomes na figura exportada: a leitura pode mudar quando a figura é reduzida para uma coluna.</p>
<h2>Revisão geográfica</h2>
<p>Os nomes disponíveis dependem da cobertura das bases e da área do mapa. Uma ausência na lista não significa que o rio não exista ou não tenha nome. Confira grafias e correspondência com os cursos antes da publicação.</p>
{box("Quando usar nomes obtidos do OpenStreetMap, inclua o crédito indicado pelo programa: © OpenStreetMap contributors. A edição do texto exibido no Mapará não altera a base de origem.")}
"""))
# ------------------------------------------------------------------ p16
P.append(sec("s16", "Costa e divisões políticas", f"""
{fig(13, 24, "Boundaries: costa, países e estados.", "side")}
<p>Em <b>Boundaries</b>, ligue a linha de costa e escolha as divisões políticas. Ajuste cor, estilo e espessura sem deixar que o fundo concorra com os registros.</p>
<p><b>State borders only for</b> restringe as divisas estaduais aos países escolhidos. Isso ajuda a reduzir informação desnecessária em mapas amplos.</p>
<p><b>Coastline from</b> permite usar Natural Earth ou, quando disponível, uma costa derivada do relevo Copernicus. A segunda opção pode melhorar a coerência visual em mapas costeiros regionais.</p>
<p>As linhas do HydroRIVERS terminam na costa desenhada no mapa. O HydroRIVERS tem uma costa própria, que em estuários largos, como a foz do Amazonas, não coincide com a do Natural Earth nem com a do relevo. Com o relevo Copernicus, áreas sem altitude ou a 0 m só são tratadas como mar perto do mar do Natural Earth. Rios largos perto do nível do mar, como o baixo Xingu, continuam sendo rio, e a água aberta os mostra.</p>
{box("A costa derivada do relevo é uma aproximação dependente da grade, não uma linha de costa exata ou atualizada para todas as marés.")}
<div class="clearfix"></div>
{fig(14, 26, "Exemplo costeiro com registros de <i>Scleromystax barbatus</i> e <i>S. prionotos</i>.", "center", width=300)}
"""))
# ------------------------------------------------------------------ p17
P.append(sec("s17", "Destacar bacias", f"""
{fig(15, 28, "Exemplo de bacia destacada e mostrada no mapa de localização.", "side")}
<p><b>Basin emphasis</b> usa o HydroBASINS para selecionar unidades que contêm os registros. Você pode escurecer a área externa, desenhar o contorno ou usar ambas as opções. O escurecimento cobre só a terra fora das bacias. O mar mantém a cor normal.</p>
<ol>
<li>Selecione o tamanho ou nível de bacia disponível no controle.</li>
<li>Ajuste <b>Darken outside the basin(s)</b> e <b>Outline the basin(s)</b>.</li>
<li>Em <b>Locator map</b>, ative a coloração da bacia se quiser mostrá-la também no mapa de localização.</li>
</ol>
<p>Os níveis 1–12 do HydroBASINS representam subdivisões hierárquicas: números maiores correspondem a subdivisões mais detalhadas. Não são classes de área com um tamanho universal.</p>
<p>Dependendo do nível escolhido, uma unidade pode representar a bacia inteira de um afluente ou apenas uma subdivisão dela. Na Amazônia, por exemplo, o nível 3 é a bacia toda, e no nível 4 o Tapajós e o Xingu aparecem cada um inteiro. Em níveis mais detalhados, o mesmo rio é dividido em trechos, e o destaque mostra só os trechos que contêm registros. Um registro na calha de um rio maior acrescenta o trecho da calha onde ele está.</p>
<p>Registros em unidades distintas podem destacar mais de uma bacia. Confira a seleção, principalmente perto de divisores de drenagem, e compare níveis se a unidade escolhida não corresponde à sua pergunta.</p>
<p class="after">Se a camada não estiver disponível, use o download de HydroBASINS na aba 4 · Data. A ausência de destaque pode ser causada por dados faltantes ou pela relação entre os pontos e as unidades selecionadas. Leia os avisos.</p>
"""))
# ------------------------------------------------------------------ p18
P.append(sec("s18", "Dados e espaço em disco", f"""
{fig(16, 30, "Aba 4 · Data: camadas disponíveis e espaço utilizado.", "side")}
<p>A aba <b>4 · Data</b> informa quais dados hidrográficos foram encontrados. Escolha a região adequada e use os botões de download quando uma camada estiver ausente.</p>
<p>Avisos e botões também podem aparecer junto à opção de rios, bacias ou lagos. O tamanho indicado ajuda a planejar o download. Aguarde sua conclusão e a preparação dos dados antes de avaliar a camada.</p>
<p>Downloads interrompidos podem ser retomados pelo botão. Se a instalação de um download falhar, o arquivo baixado fica na pasta de dados. Use o botão <b>Install</b> dessa aba para instalá-lo sem baixar de novo. Se o aviso indicar arquivo inválido ou falha de leitura, siga a orientação apresentada. Nem todo problema pode ser resolvido automaticamente.</p>
<p><b>Space used by Mapará</b> mostra o espaço ocupado por categoria. Leia o efeito indicado antes de usar <b>Remove</b>: a camada poderá precisar ser baixada novamente.</p>
<h2>O que o Mapará conserva</h2>
<ul>
<li>Rios e lagos obtidos pelo programa podem ser preparados em cópias compactas. Os originais gerenciados são removidos somente após a verificação da cópia.</li>
<li>O HydroLAKES é distribuído globalmente, mas as cópias locais são mantidas por regiões em uso. Outra região pode exigir novo download.</li>
<li>O cache de relevo tem uma política de limite de aproximadamente 1 GB e descarta blocos antigos sem uso, preservando os necessários ao mapa em processamento.</li>
</ul>
{box("Reserve hydrosheds, .relief_cache e exports ao trabalho do programa. Não use essas pastas para guardar arquivos pessoais sem relação com o Mapará. Arquive as figuras finais, os registros e os projetos importantes também em outra pasta. A pasta <b>my_relief</b>, ao contrário, é sua: a função Remove não apaga arquivos dessa pasta.")}
"""))
# ------------------------------------------------------------------ p19
P.append(sec("s19", "Moldura e coordenadas", f"""
{fig(17, 32, "Frame and coordinates e Grid lines.", "side")}
<p>Em <b>3 · Layout → Frame and coordinates</b>, escolha o intervalo, o formato e os lados em que os rótulos de coordenadas aparecem. <b>auto</b> procura um intervalo legível para a área e o tamanho da figura.</p>
<p>Use graus e minutos quando precisar de maior detalhamento na leitura da moldura. Apenas graus podem bastar em mapas amplos. Evite tantos rótulos que eles se sobreponham.</p>
<p><b>Vertical latitude labels</b> gira os rótulos de latitude. A escolha deve favorecer a leitura na largura final, não apenas na tela ampliada.</p>
<p>Em <b>Grid lines</b>, ative ou desative as linhas de grade e ajuste cor, estilo e opacidade. Uma grade discreta ajuda a localizar os registros sem encobrir relevo e hidrografia.</p>
<h2>Fontes</h2>
<p>A seção <b>Font</b> oferece Arial, Helvetica e Times New Roman. A disponibilidade efetiva depende das fontes instaladas. Se houver substituição ou diferença entre computadores, confira o arquivo exportado e seus textos.</p>
{box("Alterar a largura final modifica o espaço disponível para os elementos. Depois de escolher 8, 12, 17 cm ou um valor personalizado, confira novamente moldura, nomes e legenda.")}
"""))
# ------------------------------------------------------------------ p20
P.append(sec("s20", "Legenda, localização e escala", f"""
<div class="row">
{fig(18, 34, "Legend: conteúdo e posição.", "inrow", width=140)}
{figpair(19, "c18a", "c18b", "Locator map e Scale bar and north arrow.")}
</div>
<ul>
<li><b>Legend:</b> mostrar sempre, apenas quando houver mais de um táxon ou nunca. Ajuste canto, título, tamanho e formato dos nomes. Confira o itálico dos nomes científicos.</li>
<li><b>Locator map:</b> mostra a área do mapa em uma visão mais ampla. Ajuste canto, tamanho e, quando disponível, coloração da bacia. Em <b>Region</b>, escolha a área do mapa de localização. <b>Auto</b> usa o continente do mapa e amplia a área quando o mapa fica entre dois continentes. Perto da divisa entre continentes a escolha é aproximada: confira e, se precisar, escolha a região no menu.</li>
<li><b>Scale bar and north arrow:</b> controla escala e norte. Escolha a seta do Mapará, em forma de cauda de peixe, ou a seta clássica.</li>
</ul>
<p>A posição <b>auto</b> procura cantos com menor conflito com os pontos. Não garante espaço inteiramente livre: revise também rios, rótulos, bacias e a composição geral.</p>
{box("A escala vale para a latitude média do mapa. Em mapas com grande extensão de norte a sul, as distorções variam ao longo da figura.")}
"""))
# ------------------------------------------------------------------ p21
P.append(sec("s21", "Pré-visualização e avisos", f"""
{fig(20, 38, "Preview: Live preview, Redraw now, Zoom e Fit.", "wide", width=430)}
<ul>
<li><b>Live preview</b> redesenha após mudanças. Desligue-o para fazer vários ajustes antes de clicar em <b>Redraw now</b>. Se o seu computador for lento, deixe-o desligado: o mapa só é redesenhado quando você pedir.</li>
<li><b>Zoom</b> amplia a visualização na janela e <b>Fit</b> ajusta sua largura. Essas ações não substituem a escolha do tamanho de exportação.</li>
<li>A prévia é calculada em resolução menor que a exportação. Use-a para composição e conferência, mas examine também o arquivo final.</li>
</ul>
{fig(21, 40, "Abaixo do mapa: status, caixa de avisos e Details, com o quadro Diagnostic no fim. O exemplo mostra pontos possivelmente escondidos sob outros símbolos.", "side", width=195)}
<p>Abra os avisos para ver linhas recusadas, camadas ausentes e pontos fora da área. Em <b>Details</b>, consulte informações como fonte do relevo, grade calculada e camadas lidas. Se precisar de ajuda, copie o quadro Diagnostic, no fim de Details, e envie junto com a descrição do problema.</p>
{box("Uma figura pode ser gerada mesmo sem alguma camada solicitada. A ausência de erro fatal não confirma que todas as bases desejadas foram desenhadas.")}
"""))
# ------------------------------------------------------------------ p22
P.append(sec("s22", "Exportar: tamanho e formato", f"""
{fig(22, 42, "Parte superior de Export: largura, nome do arquivo, formato, resolução e referência do programa.", "wide", width=240)}
<table class="t2"><colgroup><col style="width:16%"><col></colgroup>
<tr><th>Formato</th><th>Uso</th></tr>
<tr><td>PNG</td><td>Imagem raster, prática para conferência e muitas submissões.</td></tr>
<tr><td>TIFF</td><td>Imagem raster com compressão sem perda. Útil quando solicitada pela revista.</td></tr>
<tr><td>PDF / SVG</td><td>Mantêm elementos como textos, símbolos e linhas em forma vetorial. O fundo de relevo continua rasterizado.</td></tr></table>
<p>Escolha a <b>largura final</b> conforme o destino: 8, 12 ou 17 cm são opções prontas, não padrões universais de todas as revistas. Há também largura personalizada. Confira a figura no tamanho em que será publicada.</p>
<p><b>600 dpi</b> é um ponto de partida para mapas com relevo. Siga a exigência da revista. Mais DPI aumenta o número de pixels, mas não cria informação geográfica ausente nos dados. Para figuras só com linhas, 1200 dpi é uma opção. A qualidade máxima e 2400 dpi, disponíveis nos ajustes avançados, podem aumentar muito o tempo e a memória necessários.</p>
<p><b>PDF</b> e <b>SVG</b> mantêm textos, símbolos e linhas como vetores, o que preserva sua nitidez em qualquer ampliação. O fundo de relevo continua raster e não ganha resolução por estar em PDF. Se a revista exige especificamente um arquivo raster (TIFF ou PNG) com certa resolução, o PDF não atende essa exigência. No SVG, cada parte do mapa (relevo, rios, lagos, limites, pontos de cada táxon, legenda) forma um grupo com nome, o que facilita a edição no Illustrator ou no Inkscape. No PDF e no SVG os textos continuam editáveis.</p>
<p>Se a legenda ou os rótulos não couberem na largura escolhida, o Mapará salva a figura mais larga e mostra um aviso. O registro da figura informa a largura escolhida e a largura salva. Para manter a largura desejada, encurte o texto ou reduza seu tamanho e exporte de novo.</p>
{box("<b>Aviso de memória.</b> Antes de criar um PNG ou TIFF, o Mapará estima a memória que a exportação vai usar. Se for demais para o computador, avisa e sugere uma resolução ou largura menores, ou PDF. Só segue se você marcar <i>Create it anyway</i>.")}
"""))
# ------------------------------------------------------------------ p23
P.append(sec("s23", "Criar, conferir e arquivar", f"""
{fig(23, "c22", "Export: texto de Métodos e referências (trecho ampliado da aba Export).", "center", width=265)}
<ol>
<li>Digite um nome em <b>File name</b>. Uma nova exportação com o mesmo nome pode substituir a cópia anterior em exports. Use nomes distintos para versões que deseja conservar.</li>
<li>Clique em <b>Create file</b> e aguarde. Leia a confirmação e eventuais avisos de memória ou gravação.</li>
<li>Confira a figura e seu registro na pasta exports. O registro leva o nome e o formato da figura, por exemplo <b>map_png_record.txt</b> para <b>map.png</b>, por isso um PNG e um PDF com o mesmo nome têm registros separados. Os botões Download oferecem cópias pelo navegador.</li>
<li>Abra a figura no tamanho final. Examine pontos, estrelas, limites, nomes e legibilidade. Confira também as fontes registradas.</li>
</ol>
<p>Se você mudar o mapa, gere um novo arquivo. O programa deixa de oferecer como atual uma exportação cujas configurações já não correspondem às selecionadas.</p>
<p>Se a cópia na pasta exports não puder ser salva, o programa avisa e o download continua disponível. Em geral a figura e o registro anteriores com o mesmo nome voltam a ficar como estavam. Quando nem isso é possível, o aviso diz que a pasta não foi restaurada (veja Problemas comuns). A mensagem de cópia salva só aparece quando a figura e o registro foram gravados juntos. Se o arquivo de um download já não existir, crie o arquivo de novo.</p>
<h2>O registro e o texto de Métodos</h2>
<p>O registro documenta a área, os táxons, categorias de pontos e fontes efetivamente usadas, incluindo versões conhecidas, créditos e referências. Diferencie pontos desenhados, fora da moldura, filtrados, excluídos e recusados. O registro traz também a soma de verificação (SHA-256) do arquivo da figura, que permite confirmar que figura e registro pertencem à mesma exportação. Revise o texto de Métodos antes de incorporá-lo ao artigo.</p>
"""))
# ------------------------------------------------------------------ p24
P.append(sec("s24", "Salvar e abrir projetos", f"""
<div class="row">
{fig(24, 46, "Save project: nome e download do projeto.", "inrow")}
{fig(25, 48, "Open project: envio de um arquivo .mapara.", "inrow")}
</div>
<p>Um <b>projeto</b> guarda um trabalho específico, e um <b>estilo</b> guarda a aparência para reutilizar. Em Save project, escolha um nome e baixe o arquivo <b>.mapara</b>. Confirme onde o navegador o salvou.</p>
<table class="t2"><colgroup><col style="width:50%"><col></colgroup>
<tr><th>Conteúdo</th><th>No projeto</th></tr>
<tr><td>Arquivos de pontos e edições da tabela</td><td>Incluídos.</td></tr>
<tr><td>Área e configurações do mapa</td><td>Incluídas conforme o formato da versão.</td></tr>
<tr><td>Arquivo próprio de elevação</td><td>Referenciado por nome e impressão digital. O conteúdo não é incorporado.</td></tr>
<tr><td>Todas as bases e o ambiente de execução</td><td>Não são uma cópia completa dentro do projeto.</td></tr></table>
<p><b>Open project</b> substitui o mapa atual. Salve-o antes se quiser preservá-lo. Se o relevo próprio não for localizado, forneça o arquivo correspondente em my_relief ou pelo caminho. O programa confere sua identidade pela <b>impressão digital</b>, um código de verificação (SHA-256) calculado a partir do conteúdo do arquivo. Nome igual não basta. O código também precisa coincidir. Escolher voltar ao relevo padrão é uma alteração consciente da fonte.</p>
{box("Reabrir recupera dados e configurações, mas uma figura idêntica também depende das bases, fontes e versão do software. Para revisão de artigos, conserve projeto, figura, registro, versão do programa e arquivos próprios.")}
"""))
# ------------------------------------------------------------------ p25
P.append(sec("s25", "Estilos para outros mapas", f"""
<div class="row">
{fig(26, 50, "Colour relief.", "inrow")}
{fig(27, 52, "Plain map.", "inrow")}
</div>
{fig(28, 54, "Greyscale for print. A comparação usa a mesma área e os mesmos registros.", "center", width=290)}
<p>Os estilos prontos <b>Colour relief</b>, <b>Plain map</b> e <b>Greyscale for print</b> são pontos de partida. Escolha um, ajuste a aparência e confira como ele funciona para a área e os táxons do seu mapa.</p>
<ul>
<li><b>Save:</b> guarda a aparência atual com um nome para reutilizar.</li>
<li><b>Delete:</b> remove um estilo personalizado.</li>
<li><b>Reset:</b> restaura os padrões. Mantém os arquivos, as edições da tabela (inclusive os nomes editados), os nomes da legenda, o agrupamento e os filtros, a área do mapa e a margem, o zoom e a pasta de dados. Restaura todos os demais ajustes (relevo, água, divisas, moldura, legenda, escala, fonte, opções de exportação e a chave Advanced settings), apaga as cores, os símbolos e os tamanhos escolhidos à mão e desfaz a escolha de relevo próprio.</li>
</ul>
{box("Estilo não substitui projeto. Salve um projeto antes de experimentar mudanças amplas se precisar voltar exatamente às configurações do trabalho atual.")}
"""))
# ------------------------------------------------------------------ p26
P.append(sec("s26", "Receitas de uso", """
<h2 class="first">Uma espécie, relevo e rios</h2>
<ol><li>Abra os registros em Files e confira Columns e Points table.</li>
<li>Em Relief, selecione regional. Em Water, ligue os rios. Baixe HydroRIVERS da região se necessário.</li>
<li>Escolha legenda, escala e mapa de localização. Em Export, defina largura e resolução, crie a figura e salve o projeto.</li></ol>
<h2>Várias espécies com cores consistentes</h2>
<ol><li>Agrupe por espécie e confira se grafias equivalentes foram padronizadas na base.</li>
<li>Escolha cores e símbolos manualmente para os táxons principais. Use símbolos em dois níveis se a comparação entre gêneros for relevante.</li>
<li>Revise a legenda após filtrar grupos. Confira também a distinção dos símbolos em escala de cinza.</li></ol>
<h2>Um mapa costeiro</h2>
<ol><li>Use uma área regional e confira os pontos costeiros nas fontes de coleta.</li>
<li>Experimente Copernicus, água aberta e a costa derivada do relevo quando disponível.</li>
<li>Examine possíveis divergências entre costa, pontos e superfícies de água.</li></ol>
<h2>Destacar a drenagem e nomear rios</h2>
<ol><li>Escolha a unidade em Basin emphasis e confira se ela representa o contexto pretendido.</li>
<li>Em River names, selecione os cursos. Ajuste texto, posição, lado e espaçamento.</li>
<li>Leia os nomes na largura final e inclua o crédito de OpenStreetMap quando essa fonte for usada.</li></ol>
<h2>Revisar uma figura meses depois</h2>
<ol><li>Abra o projeto salvo e disponibilize seus arquivos próprios e as bases necessárias.</li>
<li>Confirme a versão do programa e faça a alteração solicitada.</li>
<li>Exporte com outro nome, confira o novo registro e preserve também o projeto revisado.</li></ol>
"""))
# ------------------------------------------------------------------ p27
P.append(sec("s27", "Fontes, versões e créditos", """
<p>Use o registro de cada exportação para identificar as fontes efetivamente utilizadas. A tabela abaixo descreve as bases da versão de referência, mas não substitui a conferência das versões registradas nem das condições de uso de cada conjunto.</p>
<table class="t3"><colgroup><col style="width:22%"><col style="width:33%"><col></colgroup>
<tr><th>Camada</th><th>Fonte</th><th>Referência e crédito</th></tr>
<tr><td>Relevo terrestre</td><td>Copernicus DEM GLO-90</td><td>ESA (2021). Crédito pedido: “produced using Copernicus WorldDEM-90 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved”.</td></tr>
<tr><td>Relevo e batimetria</td><td>ETOPO 2022, 15 segundos de arco</td><td>NOAA/NCEI. Cite o conjunto de dados.</td></tr>
<tr><td>Relevo próprio</td><td>Arquivo selecionado</td><td>Cite a fonte original e cumpra suas condições de uso.</td></tr>
<tr><td>Rios e bacias</td><td>HydroRIVERS v1.0 e HydroBASINS v1c</td><td>Lehner &amp; Grill (2013), documentação e condições do HydroSHEDS.</td></tr>
<tr><td>Lagos detalhados</td><td>HydroLAKES v1.0</td><td>Messager et al. (2016).</td></tr>
<tr><td>Água aberta</td><td>JRC Global Surface Water, período 1984–2021</td><td>Pekel et al. (2016). Source: EC JRC/Google.</td></tr>
<tr><td>Costa, divisas, lagos grandes e nomes</td><td>Natural Earth</td><td>Domínio público. Informe a versão efetivamente usada, quando conhecida.</td></tr>
<tr><td>Nomes adicionais de rios</td><td>OpenStreetMap</td><td>© OpenStreetMap contributors.</td></tr></table>
<h2>Três informações diferentes</h2>
<ul>
<li><b>Origem:</b> qual instituição ou base forneceu os dados.</li>
<li><b>Referência bibliográfica:</b> qual publicação ou conjunto de dados deve ser citado.</li>
<li><b>Crédito:</b> qual atribuição deve acompanhar a figura ou seu uso, conforme as condições da fonte.</li>
</ul>
<p>A ausência de uma frase específica de crédito na figura não elimina a necessidade de identificar e citar os dados.</p>
<p>Confira o texto gerado pelo programa. Edite-o para descrever o seu procedimento, sem acrescentar fontes que não entraram na figura.</p>
"""))
# ------------------------------------------------------------------ p28
P.append(sec("s28", "Limitações e interpretação científica", f"""
<h2 class="first">Geometria e escala</h2>
<p>O Mapará usa longitude e latitude com proporção ajustada pela latitude média. A barra de escala vale nessa latitude. Em mapas com grande extensão latitudinal, a distorção muda entre as bordas, e uma mesma distância medida de leste a oeste pode ocupar comprimentos diferentes no desenho. Para medir distâncias e áreas, use uma análise geográfica apropriada.</p>
<h2>Água aberta e cobertura das bases</h2>
<p>Na implementação de referência, o JRC original, de aproximadamente 30 m, é agregado em células de 0,001 grau, que medem cerca de 110 m de norte a sul. De leste a oeste a célula encolhe com a latitude, para cerca de 100 m a 25° de latitude. Para cada célula, o Mapará calcula a fração dos pixels originais de 30 m que atendem ao limiar de ocorrência. Essa fração define a opacidade da célula, multiplicada por 1,6 e limitada a 1, o que torna os cursos estreitos mais visíveis. Ela é uma fração espacial usada só no desenho, diferente da porcentagem temporal de ocorrência descrita em “Rios, lagos e água aberta”. Isso conserva indícios de cursos estreitos, mas não equivale a desenhar seu contorno em resolução original.</p>
<p>Valores sem observação válida não são tratados como água nesse processamento. Essa limitação pode reduzir a superfície desenhada em áreas mal observadas, e não se deve assumir que seu efeito é sempre desprezível. O período usado não representa uma fotografia atual da região.</p>
<h2>Precisão dos registros</h2>
<p>Uma coordenada com muitas casas decimais não prova precisão da localidade. A conferência automática auxilia a revisão, mas não valida a ocorrência biologicamente.</p>
<h2>Relevo e aparência</h2>
<p>Cores, exagero do sombreado, agregação e resolução de exportação influenciam a aparência. Uma paleta relativa favorece a leitura local, mas limita a comparação direta de cores entre mapas. O relevo do Copernicus GLO-90 é um modelo de superfície, que inclui a copa da vegetação e construções, e não só o terreno nu. Em planícies florestadas, convém lembrar isso ao interpretar detalhes finos do relevo.</p>
{box("Antes de publicar, confira: identidade e posição dos registros, camadas usadas e ausentes, escala e legibilidade, créditos e correspondência entre figura, registro e projeto.")}
"""))
# ------------------------------------------------------------------ p29
P.append(sec("s29", "Problemas comuns", """
<table class="t2"><colgroup><col style="width:27%"><col></colgroup>
<tr><th>Situação</th><th>Como investigar</th></tr>
<tr><td>Uma camada não aparece</td><td>Leia o aviso junto à opção e sob o mapa. Confira download, região, cobertura, filtros e limiares de exibição.</td></tr>
<tr><td>Download interrompido</td><td>Use o botão de download para retomar. Se falhar novamente, confira conexão, espaço em disco e a mensagem completa.</td></tr>
<tr><td>No relief</td><td>Confira a fonte indicada no aviso. Para fonte remota, verifique conexão e disponibilidade. Para arquivo próprio, confira caminho, integridade, cobertura e sistema de coordenadas.</td></tr>
<tr><td>Arquivo próprio recusado</td><td>Leia o motivo. A rotina recusa arquivos com várias bandas ou que não consegue abrir. Use um GeoTIFF de elevação compatível.</td></tr>
<tr><td>Arquivo próprio cobre parte da área</td><td>O programa tenta preencher o restante. Se a tentativa falhar, conserva o relevo local. Resolva a causa e redesenhe.</td></tr>
<tr><td>Aviso de memória</td><td>Reduza largura ou DPI e reavalie qualidade máxima. PDF pode ajudar em certos casos, mas ainda pode conter relevo rasterizado.</td></tr>
<tr><td>Pontos faltando</td><td>Confira avisos de importação, Include, filtros de Grouping e limites de Area. Compare as categorias do registro da figura.</td></tr>
<tr><td>Ponto no mar ou distante</td><td>Confira longitude/latitude, sinais, colunas e sistema de referência. Depois verifique a fonte original e a precisão da base cartográfica.</td></tr>
<tr><td>Mapa não muda</td><td>Confira Live preview. Se estiver desligado, use Redraw now.</td></tr>
<tr><td>Versão anterior após atualizar</td><td>Se, depois de atualizar, o programa continuar mostrando a versão anterior, outra cópia do Mapará está aberta. O iniciador avisa quando o endereço do programa já está ocupado e oferece mostrar no navegador o que está aberto ali. Se for uma versão anterior, feche essa cópia e abra o Mapará de novo. Se não a encontrar, reinicie o computador.</td></tr>
<tr><td>Aviso de que a pasta exports não foi restaurada</td><td>Em geral, um dos arquivos estava em uso, por exemplo aberto em outro programa. O aviso lista o que ficou na pasta. As cópias anteriores têm nomes ocultos terminados em .old. Confira a soma de verificação antes de usar a figura e o registro da pasta.</td></tr>
<tr><td>Download antigo não é oferecido</td><td>As configurações podem ter mudado, ou o arquivo foi removido. Crie a figura novamente e leia possíveis avisos de gravação.</td></tr>
<tr><td>Projeto não abre</td><td>Leia a mensagem. Campos desconhecidos podem ser ignorados, mas formatos futuros não têm compatibilidade garantida. Use a versão que produziu o projeto quando necessário.</td></tr>
<tr><td>Relevo desaparece ao abrir um projeto</td><td>Disponibilize o arquivo próprio correspondente. Um arquivo de mesmo nome, mas conteúdo diferente, pode não atender ao requisito do projeto.</td></tr>
<tr><td>Pasta ocupa muito espaço</td><td>Consulte Space used by Mapará. Preserve os trabalhos antes de remover exports e confira quais camadas precisarão de novo download.</td></tr></table>
<p>Ao pedir ajuda, descreva a sequência de ações. Em Details, o quadro Diagnostic reúne versões, sistema e o último erro. Copie esse texto e envie junto com a descrição do problema. Ele nunca inclui registros, coordenadas, nomes de táxons ou nomes de arquivos. Compartilhe um exemplo mínimo de dados apenas quando puder divulgá-lo.</p>
"""))
# ------------------------------------------------------------------ p30
P.append(sec("s30", "Glossário e citação do Mapará", """
<table class="t2"><colgroup><col style="width:24%"><col></colgroup>
<tr><th>Termo</th><th>Significado neste manual</th></tr>
<tr><td>CSV</td><td>Tabela em arquivo de texto, com campos separados por um delimitador.</td></tr>
<tr><td>KML / KMZ</td><td>Formatos geográficos usados pelo Google Earth. KMZ é um pacote compactado.</td></tr>
<tr><td>GeoTIFF</td><td>Raster com informações de localização, que neste uso contém elevações.</td></tr>
<tr><td>MDE (DEM)</td><td>Modelo digital de elevação, ou DEM em inglês. Raster que registra a altitude em cada célula. O Copernicus GLO-90 e o ETOPO 2022 são exemplos.</td></tr>
<tr><td>WGS 84</td><td>Sistema de referência usado para longitude e latitude dos pontos.</td></tr>
<tr><td>DPI</td><td>Densidade de pixels por polegada na imagem exportada.</td></tr>
<tr><td>Resolução espacial</td><td>Tamanho da célula ou detalhe espacial da base geográfica.</td></tr>
<tr><td>HydroSHEDS</td><td>Família de dados que inclui HydroRIVERS, HydroBASINS e HydroLAKES.</td></tr>
<tr><td>Ocorrência de água</td><td>Frequência estimada de detecção de água, calculada para cada mês do calendário, juntando os anos, e depois combinada pela média dos valores mensais. Não é uma contagem direta de dias.</td></tr>
<tr><td>Estilo</td><td>Conjunto reutilizável de opções de aparência.</td></tr>
<tr><td>Projeto</td><td>Trabalho salvo em .mapara, com dados de pontos e configurações.</td></tr>
<tr><td>Registro da figura</td><td>Texto que documenta os dados e as escolhas de uma exportação.</td></tr></table>
<h2>Como citar</h2>
<p>Cite a versão efetivamente utilizada. Copie a referência exibida na aba Export ou no registro da figura. Para a versão de referência deste manual:</p>
<div class="callout">Moreira, C. R. (2026). <i>Mapará: mapas rápidos de distribuição de peixes</i>. Versão @VERSION@. Programa de computador. <a href="https://doi.org/10.5281/zenodo.24134574">https://doi.org/10.5281/zenodo.24134574</a></div>
<p>Repositório: <a href="https://github.com/Cristiano-Moreira/mapara">github.com/Cristiano-Moreira/mapara</a>. Inclua o DOI da versão utilizada. Cite também as bases que contribuíram para o mapa.</p>
<p class="note">Este manual (revisão @REV@) descreve o Mapará @VERSION@ (funcionamento e capturas de tela). Autor: Cristiano Rangel Moreira. Desenvolvido na Universidade Federal do Rio de Janeiro (UFRJ). Revisão: @MONTH_PT@.</p>
"""))
# ------------------------------------------------------------------ p31
P.append(sec("s31", "Referências e documentação", """
<p>As referências abaixo apoiam a identificação dos dados e a interpretação dos recursos. Consulte o registro da sua figura para selecionar as que se aplicam ao trabalho.</p>
<p class="ref">European Space Agency (2021). Copernicus DEM: Global and European Digital Elevation Model (COP-DEM), GLO-90. <a href="https://doi.org/10.5270/ESA-c5d3d65">doi:10.5270/ESA-c5d3d65</a>.</p>
<p class="ref">NOAA National Centers for Environmental Information. ETOPO 2022 15 Arc-Second Global Relief Model. <a href="https://doi.org/10.25921/fd45-gt74">doi:10.25921/fd45-gt74</a>.</p>
<p class="ref">Lehner, B. &amp; Grill, G. (2013). Global river hydrography and network routing: baseline data and new approaches to study the world’s large river systems. <i>Hydrological Processes</i>, 27, 2171–2186. <a href="https://doi.org/10.1002/hyp.9740">doi:10.1002/hyp.9740</a>.</p>
<p class="ref">Messager, M. L. et al. (2016). Estimating the volume and age of water stored in global lakes using a geo-statistical approach. <i>Nature Communications</i>, 7, 13603. <a href="https://doi.org/10.1038/ncomms13603">doi:10.1038/ncomms13603</a>.</p>
<p class="ref">Pekel, J.-F., Cottam, A., Gorelick, N. &amp; Belward, A. S. (2016). High-resolution mapping of global surface water and its long-term changes. <i>Nature</i>, 540, 418–422. <a href="https://doi.org/10.1038/nature20584">doi:10.1038/nature20584</a>.</p>
<p class="ref">Joint Research Centre. Global Surface Water: Data Users Guide, v4, conjunto 1984–2021. Documentação de ocorrência, sazonalidade e observações válidas. <a href="https://storage.googleapis.com/global-surface-water/downloads_ancillary/DataUsersGuidev2021.pdf">Guia de dados do JRC (PDF)</a>.</p>
<p class="ref">HydroSHEDS. HydroRIVERS, versão 1.0. <a href="https://www.hydrosheds.org/products/hydrorivers">hydrosheds.org/products/hydrorivers</a>.</p>
<p class="ref">HydroSHEDS. HydroBASINS, versão 1c. <a href="https://www.hydrosheds.org/products/hydrobasins">hydrosheds.org/products/hydrobasins</a>.</p>
<p class="ref">HydroSHEDS. HydroLAKES, versão 1.0. <a href="https://www.hydrosheds.org/products/hydrolakes">hydrosheds.org/products/hydrolakes</a>.</p>
<p class="ref">Natural Earth. Free vector and raster map data. <a href="https://www.naturalearthdata.com">naturalearthdata.com</a>. Informe a versão efetivamente utilizada quando conhecida.</p>
<p class="ref">OpenStreetMap contributors. OpenStreetMap. <a href="https://www.openstreetmap.org/copyright">openstreetmap.org/copyright</a>.</p>
<p>Para manter um trabalho reproduzível, arquive em conjunto: projeto .mapara, figura final, seu registro (por exemplo map_png_record.txt), versão do Mapará e arquivos de elevação próprios. Documente qualquer edição feita posteriormente em outro programa.</p>
"""))


# ------------------------------------------------------------------ agradecimentos
P.append(sec("s32", "Agradecimentos", """
<p>O Mapará deve muito a quem se dispôs a testá-lo quando ainda estava em construção. Agradeço a Sara Mortara, Gilberto N. Salvador, Fábio Hepp, Igor Souto-Santos, Gilson Iack Ximenes, Sofia Maia, Bárbara Calegari, Daniela Marín Zúñiga, Fernando Cesar Paiva Dagosta, Lucas Medeiros e José Pombal Jr., que testaram versões anteriores, fizeram sugestões importantes, apontaram falhas e dificuldades e ajudaram a melhorar as versões seguintes. As observações de cada um também tornaram este manual mais claro.</p>
"""))

# ------------------------------------------------------------------ assemble
toc = "".join(f'<li><a href="#{i}">{t}</a></li>' for i, t in SECTIONS)
CSS = """
@page { size: A4; margin: 62pt 50pt 58pt 50pt;
  @top-left { content: "MAPARÁ  /  MANUAL DO USUÁRIO"; font: 8pt 'DejaVu Sans'; color: #60707a;
              width: 100%; border-bottom: 0.6pt solid #dbe3e6; padding-bottom: 7pt; vertical-align: bottom; }
  @bottom-left { content: "Manual, revisão @REV@ · Mapará @VERSION@ · @MONTH_PT@"; font: 8pt 'DejaVu Sans'; color: #60707a; }
  @bottom-right { content: counter(page); font: bold 9pt 'DejaVu Sans'; color: #60707a; } }
@page :first { margin: 0; background: #153448; @top-left { content: none; border: none; } @bottom-left { content: none; } @bottom-right { content: none; } }
html, body { margin: 0; }
html { font-family: 'DejaVu Sans'; font-size: 10.1pt; color: #263741; line-height: 1.37; }
section { break-before: page; margin-left: 6pt; margin-right: 6pt; }
section:first-of-type { break-before: auto; }
h1 { font-size: 22pt; color: #153448; margin: 0 0 14pt; bookmark-level: 1; bookmark-label: content(); line-height: 1.2; }
h2 { font-size: 12.3pt; color: #247a83; margin: 15pt 0 5pt; clear: both; break-after: avoid; }
h2.first { margin-top: 2pt; clear: none; }
p { margin: 0 0 7pt; }
p.note { font-size: 9pt; color: #46555f; } p.after { clear: both; }
p.ref { font-size: 9pt; margin: 0 0 7pt; padding-left: 14pt; text-indent: -14pt; }
ul, ol { margin: 0 0 9pt; padding-left: 0; list-style: none; }
ol { counter-reset: n; } ol li { counter-increment: n; }
li { margin-bottom: 4.5pt; padding-left: 15pt; text-indent: -15pt; }
ol li::before { content: counter(n) "."; font-weight: bold; display: inline-block; width: 15pt; text-indent: 0; }
ul li::before { content: "•"; display: inline-block; width: 15pt; text-indent: 0; }
.callout { display: flow-root; overflow: hidden; background: #edf4f5; border: 0.6pt solid #d3e1e4; padding: 8pt 10pt;
           color: #153448; font-size: 9.6pt; margin: 8pt 0 10pt; break-inside: avoid; }
.clearfix { clear: both; }
ul.compact { margin-bottom: 6pt; columns: 2; column-gap: 16pt; } ul.compact li { break-inside: avoid; } ul.compact li { margin-bottom: 1pt; font-size: 9.5pt; line-height: 1.3; }
a[href^="http"] { color: #1d6c8a; text-decoration: underline; text-decoration-color: #a9cbd8; overflow-wrap: anywhere; }
.pair { display: flex; gap: 12pt; align-items: flex-start; }
.pair img { display: block; }
figure { margin: 0 0 8pt; break-inside: avoid; }
figure img { display: block; width: 100%; }
figcaption { font-size: 8.2pt; color: #60707a; line-height: 1.3; margin-top: 4pt; }
figure.side { float: left; margin: 0 16pt 8pt 0; }
figure.wide { margin: 0 0 10pt; }
figure.center { margin: 8pt auto 10pt; text-align: left; }
.row { display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8pt; }
figure.inrow { margin: 0; }
table { border-collapse: collapse; width: 100%; margin: 8pt 0 10pt; font-size: 8.7pt; clear: both; }
th { background: #edf4f5; text-align: left; color: #153448; border-bottom: 1.2pt solid #247a83; padding: 5pt 8pt; }
td { padding: 5pt 8pt; border-bottom: 0.5pt solid #e2e8ea; vertical-align: top; }
tr:nth-child(even) td { background: #f7f9fa; }
tr { break-inside: avoid; }
.cover > * { margin-top: 6pt; margin-left: 6pt; }
.cover .bleed { position: absolute; left: -20pt; top: -20pt; width: 640pt; height: 890pt; margin: 0; background: #153448; z-index: -1; }
.cover { height: 841pt; background: #153448; color: #fff; position: relative; break-after: page; }
.cover img { position: absolute; left: 66pt; top: 255pt; width: 462pt; }
.cover .t { position: absolute; left: 60pt; top: 445pt; font-size: 44pt; font-weight: bold; letter-spacing: 1pt; line-height: 1; }
.cover .s { position: absolute; left: 60pt; top: 505pt; font-size: 13pt; }
.cover .r { position: absolute; left: 60pt; top: 545pt; width: 90pt; height: 3pt; background: #b3262d; }
.cover .m { position: absolute; left: 60pt; top: 573pt; font-size: 21pt; }
.cover .v { position: absolute; left: 60pt; top: 611pt; font-size: 10pt; }
.cover .a { position: absolute; left: 60pt; top: 712pt; font-size: 11pt; font-weight: bold; }
.cover .i { position: absolute; left: 60pt; top: 734pt; font-size: 9.5pt; line-height: 1.6; }
.toc ol { margin-top: 10pt; } .toc li { margin-bottom: 4.2pt; padding-left: 0; text-indent: 0; } .toc li::before { content: none; }
.toc a { color: #263741; text-decoration: none; display: block; }
.toc a::after { content: leader('.') target-counter(attr(href), page); }
"""
body = f"""
<div class="cover"><div class="bleed"></div><img src="img/cover_logo.png"><div class="t">MAPARÁ</div>
<div class="s">mapas rápidos de distribuição de peixes</div><div class="r"></div>
<div class="m">Manual do usuário</div><div class="v">Programa: Mapará versão @VERSION@<br>Manual: revisão @REV@</div>
<div class="a">Cristiano Rangel Moreira</div>
<div class="i">Museu Nacional / Universidade Federal do Rio de Janeiro<br>@MONTH_PT_CAP@</div></div>
<section class="toc"><h1>Encontre o que precisa</h1>
<p>Use o sumário clicável ou os marcadores do PDF. Os nomes dos controles seguem a interface em inglês.</p>
<ol>{toc}</ol></section>
{''.join(P)}"""
doc = f'<html lang="pt-BR"><head><meta charset="utf-8"><title>Mapará: Manual do usuário (revisão @REV@)</title><meta name="author" content="Cristiano Rangel Moreira"><meta name="description" content="Manual do usuário do Mapará, revisão @REV@, descrevendo a versão @VERSION@ do programa."><meta name="keywords" content="Mapará, mapas de distribuição, peixes, manual"><style>{CSS}</style></head><body>{body}</body></html>'
open("manual.html", "w", encoding="utf-8").write(edition.fill(doc))
HTML("manual.html", base_url=".").write_pdf("Manual_Mapara.pdf")
print("pages ok")
