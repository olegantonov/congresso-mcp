"""Confirma os números do vídeo com a versão local, uma consulta por vez, e grava só os totais (sem nomes).
Uso, na raiz do repositório: uv run --no-sync python CAMINHO/consultas.py CAMINHO/numeros.json"""
import asyncio, collections, datetime as d, json, sys

SEMANA = {"data_inicio": "2026-12-07", "data_fim": "2026-12-11", "limite": 100}
CHAMADAS = [
    ("congresso_acompanhar_proposicao", {"sigla": "PLP", "numero": 167, "ano": 2024}),
    ("camara_votacao", {"id_votacao": "2463712-40"}),
    ("senado_votacoes", {"data_inicio": "2025-07-02", "data_fim": "2025-07-02"}),
    ("camara_agenda", SEMANA),
    ("senado_agenda", SEMANA),
]

def resumo(r):
    p, vc, vs, ac, ag = (r[n]["dados"] for n, _ in CHAMADAS)
    vs = next(v for v in vs["itens"] if v["materia"] == "PLP 167/2024")
    tipos = collections.Counter(e["tipo"] for e in ac["itens"])
    plen, com = ag["plenario"]["total"], ag["comissoes"]["total"]
    dl, au = tipos["Reunião Deliberativa"], tipos["Audiência Pública"]
    return {
        "consulta_em": r["consulta_em"],
        "chamadas": [f"{n} {json.dumps(a, ensure_ascii=False)}" for n, a in CHAMADAS],
        "camara_situacao": p["camara"]["situacao"], "camara_apresentacao": p["camara"]["apresentacao"][:10],
        "senado_norma": p["senado"]["norma_gerada"]["descricao"], "vinculo_confirmado": p["vinculo_confirmado"],
        "camara_placar": vc["placar"], "camara_votacao_data": vc["data"][:10],
        "senado_placar": vs["placar"], "senado_votacao_data": vs["data"],
        "camara_eventos": len(ac["itens"]), "camara_reunioes_deliberativas": dl, "camara_audiencias_publicas": au,
        "camara_outros": len(ac["itens"]) - dl - au,
        "senado_eventos": plen + com, "senado_sessoes_plenario": plen, "senado_fora_do_plenario": com,
    }

async def consultar():
    from mcp import Client
    from congresso_mcp.server import criar_servidor
    r = {"consulta_em": d.datetime.now().isoformat(timespec="seconds")}
    async with Client(criar_servidor()) as c:
        for nome, args in CHAMADAS:
            x = await c.call_tool(nome, args)
            if x.is_error:
                sys.exit(f"{nome}: {x.content[0].text}")
            r[nome] = {"dados": json.loads(x.content[0].text)}
            await asyncio.sleep(3)
    return r

if __name__ == "__main__":
    bruto = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else asyncio.run(consultar())
    json.dump(resumo(bruto), open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
