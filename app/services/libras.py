
import re
import unicodedata

from app.services.supabase import supabase_request


def normalizar_palavra(palavra: str) -> str:
    palavra = palavra.strip().lower()
    palavra = unicodedata.normalize("NFKC", palavra)
    palavra = re.sub(r"^[^\w]+|[^\w]+$", "", palavra)
    return palavra


def gerar_slug(palavra: str) -> str:
    palavra = unicodedata.normalize("NFKD", palavra)
    palavra = palavra.encode("ascii", "ignore").decode("ascii")
    palavra = re.sub(r"[^a-zA-Z0-9]+", "-", palavra)
    return palavra.strip("-").lower()


async def buscar_sinal(palavra: str):
    palavra_normalizada = normalizar_palavra(palavra)

    if not palavra_normalizada:
        return None

    # Busca pela palavra exata, ignorando maiúsculas e minúsculas.
    sinais = await supabase_request(
        method="GET",
        path="/rest/v1/sinais",
        params={
            "select": "id,palavra,slug,descricao,exemplo_uso,fonte,referencia_url",
            "palavra": f"ilike.{palavra_normalizada}",
            "status": "eq.publicado",
            "limit": 1
        }
    )

    # Se não encontrar, tenta localizar pelo slug.
    if not sinais:
        slug = gerar_slug(palavra_normalizada)

        sinais = await supabase_request(
            method="GET",
            path="/rest/v1/sinais",
            params={
                "select": "id,palavra,slug,descricao,exemplo_uso,fonte,referencia_url",
                "slug": f"eq.{slug}",
                "status": "eq.publicado",
                "limit": 1
            }
        )

    if not sinais:
        return None

    sinal = sinais[0]

    # Busca os vídeos publicados associados ao sinal.
    videos = await supabase_request(
        method="GET",
        path="/rest/v1/videos_sinais",
        params={
            "select": "id,titulo,descricao,url_video,tipo_video,angulo_camera,ordem,principal,fonte,licenca",
            "sinal_id": f"eq.{sinal['id']}",
            "status": "eq.publicado",
            "order": "ordem.asc"
        }
    )

    # Prioriza o vídeo marcado como principal.
    videos = videos or []
    videos.sort(
        key=lambda video: (
            not bool(video.get("principal")),
            video.get("ordem") or 0
        )
    )

    video_principal = videos[0] if videos else None

    return {
        "sinal_id": sinal["id"],
        "palavra": sinal["palavra"],
        "descricao": sinal.get("descricao"),
        "exemplo_uso": sinal.get("exemplo_uso"),
        "fonte": sinal.get("fonte"),
        "referencia_url": sinal.get("referencia_url"),
        "sinal_disponivel": video_principal is not None,
        "video_url": (
            video_principal["url_video"]
            if video_principal else None
        ),
        "videos": videos,
        "status": (
            "available" if video_principal
            else "video_pending"
        )
    }


async def text_to_sign(texto: str):
    palavras = texto.strip().split()

    if not palavras:
        return {
            "texto_original": texto,
            "palavras": [],
            "status": "empty"
        }

    resultados = []

    for palavra in palavras:
        sinal = await buscar_sinal(palavra)

        if sinal:
            resultados.append(sinal)
        else:
            resultados.append({
                "palavra": palavra,
                "sinal_disponivel": False,
                "video_url": None,
                "videos": [],
                "status": "pending_dictionary"
            })

    return {
        "texto_original": texto,
        "palavras": resultados,
        "status": "dictionary_lookup",
        "notice": (
            "Consulta ao dicionário do HAVEN. "
            "A apresentação palavra por palavra é didática "
            "e não constitui tradução gramatical completa para Libras."
        )
    }


def sign_to_text():
    return {
        "status": "not_implemented",
        "message": (
            "O reconhecimento de sinais ainda não está conectado "
            "a um modelo de visão computacional."
        )
    }
