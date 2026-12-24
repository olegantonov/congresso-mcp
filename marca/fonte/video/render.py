"""Renderiza video.html. Uso:
  render.py folha h|v SAIDA.png [t1,t2,...]    folha de contato
  render.py quadro h|v SAIDA.png T             um quadro em PNG
  render.py video h|v SAIDA.mp4                filme completo (30 fps, H.264, sem áudio)"""
import pathlib, subprocess, sys
from playwright.sync_api import sync_playwright

FPS = 30
AQUI = pathlib.Path(__file__).resolve().parent
modo, f, saida = sys.argv[1:4]
w, h = (1920, 1080) if f == "h" else (1080, 1350)
with sync_playwright() as p:
    nav = p.chromium.launch()
    pg = nav.new_page(viewport={"width": w, "height": h})
    pg.goto(f"{AQUI.as_uri()}/video.html?f={f}")
    pg.evaluate("document.fonts.load('600 40px LF').then(()=>document.fonts.ready)")
    foto = lambda: pg.screenshot(type="png")
    if modo == "quadro":
        pg.evaluate(f"quadro({float(sys.argv[4])})")
        pathlib.Path(saida).write_bytes(foto())
    elif modo == "folha":
        ts = [float(x) for x in sys.argv[4].split(",")]
        col = 2 if f == "h" else 4
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-c:v", "png", "-i", "-", "-vf",
                               f"scale={1000 // col - 8}:-2:flags=lanczos,tile={col}x{-(-len(ts) // col)}:padding=6:margin=3:color=gray",
                               "-frames:v", "1", "-update", "1", saida], stdin=subprocess.PIPE)
        for t in ts:
            pg.evaluate(f"quadro({t})")
            ff.stdin.write(foto())
        ff.stdin.close()
        ff.wait()
        # texto que sai da tela ou da própria caixa
        print(pg.evaluate("""()=>[...document.querySelectorAll('[data-i]')].flatMap(e=>{const g=document.createRange();g.selectNodeContents(e);
          const r=g.getBoundingClientRect(),p=palco.getBoundingClientRect();return r.left<60||r.right>p.width-60||r.bottom>p.height-40?[e.textContent.slice(0,40)+' '+[r.left,r.right,r.bottom].map(Math.round)]:[]})"""))
    else:
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "png", "-i", "-",
               "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "17",
               "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-movflags", "+faststart", "-an", "-map_metadata", "-1", "-metadata", "title=Congresso Aberto", saida]
        ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        n, ant, img, novos = round(pg.evaluate("DUR") * FPS), None, None, 0
        for i in range(n):
            s = pg.evaluate(f"quadro({i / FPS})")
            if s != ant:
                img, ant, novos = foto(), s, novos + 1
            ff.stdin.write(img)
            if i % 150 == 0:
                print(i, "/", n, "quadros novos:", novos, flush=True)
        ff.stdin.close()
        sys.exit(ff.wait())
    nav.close()
