s2=open("build_rev.py",encoding="utf-8").read()
head=s2[:s2.index("P = []")]; tail=s2[s2.index("# ------------------------------------------------------------------ assemble"):]
head=head.replace("<b>Figura {num}.</b>","<b>Figure {num}.</b>")
rep=[("MAPARÁ  /  MANUAL DO USUÁRIO","MAPARÁ  /  USER MANUAL"),
("Manual, revisão @REV@ · Mapará @VERSION@ · @MONTH_PT@","Manual revision @REV@ · Mapará @VERSION@ · @MONTH_EN@"),
('<div class="m">Manual do usuário</div>','<div class="m">User manual</div>'),
("Programa: Mapará versão @VERSION@<br>Manual: revisão @REV@","Software: Mapará version @VERSION@<br>Manual: revision @REV@"),
("@MONTH_PT_CAP@","@MONTH_EN@"),("<h1>Encontre o que precisa</h1>","<h1>Find what you need</h1>"),
("<p>Use o sumário clicável ou os marcadores do PDF. Os nomes dos controles seguem a interface em inglês.</p>","<p>Use the clickable contents or the PDF bookmarks. Control names follow the English interface.</p>"),
('<html lang="pt-BR">','<html lang="en">'),
("<title>Mapará: Manual do usuário (revisão @REV@)</title>","<title>Mapará: User manual (revision @REV@)</title>"),
('content="Manual do usuário do Mapará, revisão @REV@, descrevendo a versão @VERSION@ do programa."','content="Mapará user manual, revision @REV@, describing version @VERSION@ of the program."'),
('content="Mapará, mapas de distribuição, peixes, manual"','content="Mapará, distribution maps, fishes, manual"'),
('open("manual.html", "w"','open("manual_en.html", "w"'),
('HTML("manual.html", base_url=".").write_pdf("Manual_Mapara.pdf")','HTML("manual_en.html", base_url=".").write_pdf("Manual_Mapara_EN.pdf")')]
for a,b in rep:
    assert a in tail, a[:60]; tail=tail.replace(a,b)
body="".join(open(f"en_content{i}.py",encoding="utf-8").read()+"\n" for i in (1,2,3))
open("build_en.py","w",encoding="utf-8").write(head+body+"\n"+tail)
print("build_en.py regenerated")
