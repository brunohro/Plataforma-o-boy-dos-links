### View que receberá as funções auxiliares da plataforma
from functools import wraps


from django.db.models import Count
from django.utils import timezone
from ..models import Cupom, Favorito, Oferta,  ClickOferta, FavoritoCupom, Visita


#########################################################
# CONSTANTES
#########################################################

TEMPLATE_PAINEL = "plataforma/adm/painel_adm.html"
TEMPLATE_INDEX = "plataforma/index.html"
TEMPLATE_LOGIN = "plataforma/login/login.html"
TEMPLATE_CADASTRO = "plataforma/login/cadastro.html"
TEMPLATE_CADASTRO_ETAPA2 = "plataforma/login/cadastroetapa2.html"


#########################################################
# FUNÇÕES AUXILIARES (QUERYSETS / INTERAÇÕES)
#########################################################

# views.py
from django.shortcuts import render
from django.db.models import Q
from ..models import Oferta


def cupons_ativos_qs():
    """Cupons em vigência no momento."""
    agora = timezone.now()
    return (
        Cupom.objects
        .filter(ativo=True, data_validade__gte=agora)
        .select_related("loja")
        .annotate(
            total_usos=Count("clicks_registros_cupons", distinct=True),
            total_favoritos=Count("favoritoscupons", distinct=True),
        )
    )


def ofertas_ativas_qs():
    """Ofertas em vigência no momento."""
    agora = timezone.now()
    return (
        Oferta.objects
        .filter(ativo=True, data_inicio__lte=agora, data_fim__gte=agora)
        .select_related("loja", "categoria", "cupom")
        .annotate(
            total_curtidas=Count("produto__curtidas", distinct=True),
            total_favoritos=Count("favoritos", distinct=True),
            total_clicks=Count("clicks_registros", distinct=True),
        )
    )


def interacoes(user):
    """Retorna as interações do usuário com as ofertas."""
    if user.is_authenticated:
        votos = (
            Oferta.objects
            .filter(produto__curtidas__usuario=user)
            .values_list("id", flat=True)
        )
        favoritos = Favorito.objects.filter(usuario=user).values_list("oferta_id", flat=True)
        favoritos_cupons = FavoritoCupom.objects.filter(usuario=user).values_list("cupom_id", flat=True)
        votos = set(votos)
        favoritos = set(favoritos)
        return {
            "votos": votos,
            "favoritos": favoritos,
            "votos_ids": votos,
            "favoritos_ids": favoritos,
            "favoritos_cupons_ids": set(favoritos_cupons),
        }
    return {
        "votos": set(),
        "favoritos": set(),
        "votos_ids": set(),
        "favoritos_ids": set(),
        "favoritos_cupons_ids": set(),
    }


def registrar_visita(request):
    """Grava uma Visita: no máximo uma por sessão (navegador) a cada dia."""
    hoje = timezone.localdate().isoformat()
    if request.session.get("visita_registrada") == hoje:
        return
    usuario = request.user if request.user.is_authenticated else None
    Visita.objects.create(usuario=usuario)
    request.session["visita_registrada"] = hoje


def conta_visita(view):
    """Decorator: conta uma visita quando a página abre com sucesso (GET e resposta 200)."""
    @wraps(view)
    def interna(request, *args, **kwargs):
        resposta = view(request, *args, **kwargs)
        if request.method == "GET" and resposta.status_code == 200:
            try:
                registrar_visita(request)
            except Exception:
                pass
        return resposta
    return interna


def ofertas_recomendadas(user, base=None):
    """Ofertas recomendadas com base nos clicks, curtidas e favoritos do usuário."""
    if base is None:
        base = ofertas_ativas_qs()

    
    if not user.is_authenticated:
        return base.order_by("-total_clicks")

    categorias = set(
        ClickOferta.objects.filter(usuario=user).values_list("oferta__categoria_id", flat=True)
    )
    categorias |= set(
        Oferta.objects.filter(produto__curtidas__usuario=user).values_list("categoria_id", flat=True)
    )
    categorias |= set(
        Favorito.objects.filter(usuario=user).values_list("oferta__categoria_id", flat=True)
    )
    categorias.discard(None)

    # ofertas que ele já viu não voltam
    ja_vistas = set(ClickOferta.objects.filter(usuario=user).values_list("oferta_id", flat=True))
    ja_vistas |= set(Oferta.objects.filter(produto__curtidas__usuario=user).values_list("id", flat=True))
    ja_vistas |= set(Favorito.objects.filter(usuario=user).values_list("oferta_id", flat=True))

    # sem histórico ainda: mostra as mais acessadas
    if not categorias:
        return base.order_by("-total_clicks")

    return (
        base
        .filter(categoria_id__in=categorias)
        .exclude(id__in=ja_vistas)
        .order_by("-total_clicks", "-data_inicio")
    )