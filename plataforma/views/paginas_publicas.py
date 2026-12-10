### View que receberá as páginas públicas do sistema
#########################################################
# IMPORTS
#########################################################
from django.db.models import Count, Q
from django.shortcuts import render
from django.utils import timezone
from ..models import Banner, Categoria, Cupom, LojaParceira, Oferta, Produto
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from .funcoes_auxiliares import conta_visita, ofertas_ativas_qs, ofertas_recomendadas, cupons_ativos_qs, interacoes


#########################################################
# CONSTANTES
#########################################################

TEMPLATE_PAINEL = "plataforma/adm/painel_adm.html"
TEMPLATE_INDEX = "plataforma/index.html"
TEMPLATE_LOGIN = "plataforma/login/login.html"
TEMPLATE_CADASTRO = "plataforma/login/cadastro.html"
TEMPLATE_CADASTRO_ETAPA2 = "plataforma/login/cadastroetapa2.html"


#########################################################
# PÁGINAS PÚBLICAS (USUÁRIO)
#########################################################


# MEU PERFIL 
@login_required
def minha_conta(request, id):
    usuario = request.user
    return render(request, "plataforma/minha_conta.html", {"usuario": usuario})


# =========================================================
# PÁGINA INICIAL
# =========================================================

@conta_visita
def home(request):
    agora = timezone.now()
    ativas = ofertas_ativas_qs()
    recentes = ativas.filter(is_relampago=False, is_destaque=False).order_by("-criado_em")[:8]
    ofertas_relampago = ativas.filter(is_relampago=True).order_by("data_fim")[:4]
    ofertas_destaque = ativas.filter(is_destaque=True, is_relampago=False).order_by("-criado_em")[:8]
    mais_votadas = ativas.filter(total_curtidas__gt=0).order_by("-total_curtidas", "-criado_em")[:8]
    mais_favoritas = ativas.order_by("-total_favoritos")[:8]
    mais_acessadas = ativas.order_by("-total_clicks")[:8]
    recomendadas = ofertas_recomendadas(request.user)[:8]
    banners = Banner.objects.filter(ativo=True).order_by("ordem")

    lojas_parceiras = (
        LojaParceira.objects
        .annotate(
            total_cupons=Count(
                "cupons",
                filter=Q(cupons__ativo=True, cupons__data_validade__gte=agora),
            )
        )
        .order_by("nome")
    )

    categorias = (
        Categoria.objects
        .annotate(
            total_ativas=Count(
                "ofertas",
                filter=Q(ofertas__ativo=True, ofertas__data_inicio__lte=agora, ofertas__data_fim__gte=agora),
            )
        )
        .order_by("-total_ativas", "nome")[:12]
    )


    cupons = cupons_ativos_qs().order_by("data_validade")[:6]

    return render(request, TEMPLATE_INDEX, {
        "recentes": recentes,
        "categorias": categorias,
        "cupons": cupons,
        "ofertas_relampago": ofertas_relampago,
        "ofertas_destaque": ofertas_destaque,
        "lojas_parceiras": lojas_parceiras,
        "mais_votadas": mais_votadas,
        "mais_favoritas": mais_favoritas,
        "mais_acessadas": mais_acessadas,
        "recomendadas": recomendadas,
        "banners": banners,
        **interacoes(request.user),
    })


# =========================================================
# PÁGINA DE OFERTAS - USUÁRIO
# =========================================================

@conta_visita
@login_required
def ofertas(request, tipo="todas"):
    lista = ofertas_ativas_qs().order_by("data_fim")
    categorias = Categoria.objects.all()

    categoria_atual = request.GET.get("categoria", "")
    termo = request.GET.get("q", "").strip()

    if tipo == "relampago":
        lista = lista.filter(is_relampago=True)

    if tipo == "destaque":
        lista = lista.filter(is_destaque=True, is_relampago=False)

    if categoria_atual:
        lista = lista.filter(categoria__id=categoria_atual)

    if tipo == "recomendados":
        lista = ofertas_recomendadas(request.user, base=lista)

    if termo:
        lista = lista.filter(
            Q(nome_produto__icontains=termo)
            | Q(descricao__icontains=termo)
            | Q(loja__nome__icontains=termo)
            | Q(categoria__nome__icontains=termo)
        ).distinct()

    ordem = request.GET.get("ordem", "")
    if ordem == "" and tipo != "recomendados":
        ordem = "recentes"

    if ordem == "recentes":
        lista = lista.order_by("-criado_em")
    elif ordem == "mais-acessados":
        lista = lista.order_by("-total_clicks", "-criado_em")
    elif ordem == "mais-curtidos":
        lista = lista.order_by("-total_curtidas", "-criado_em")

    paginator = Paginator(lista, 8) 
    pagina_atual = paginator.get_page(request.GET.get("page"))

    context = {
        "ofertas": pagina_atual,
        "categorias": categorias,
        "tipo_pagina": tipo,
        "categoria_atual": categoria_atual,
        "ordem_atual": ordem,
        "termo": termo,
        **interacoes(request.user),
    }

    return render(request, "plataforma/ofertas.html", context)


# =========================================================
# PÁGINA DE CUPONS - USUÁRIO
# =========================================================

@conta_visita
@login_required
def cupons(request):
    lista = cupons_ativos_qs().order_by("data_validade")

    paginator = Paginator(lista, 2) 
    pagina_atual = paginator.get_page(request.GET.get("page"))

    return render(request, "plataforma/cupons.html", {
        "cupons": pagina_atual,
        "page_obj": pagina_atual,
        "total_cupons": paginator.count,
        **interacoes(request.user),
    })


# =========================================================
# PÁGINA DE FAVORITOS - USUÁRIO
# =========================================================

@conta_visita
@login_required
def favoritos(request):

    # ==========================================
    # 1. OFERTAS FAVORITAS
    # ==========================================

    ofertas_qs = (
        Oferta.objects
        .filter(favoritos__usuario=request.user)
        .select_related("loja")
        .order_by("-favoritos__criado_em")
    )

    ofertas_paginacao = Paginator(ofertas_qs, 4)
    ofertas_favoritas = ofertas_paginacao.get_page(
        request.GET.get("ofertas_page")
    )

    # ==========================================
    # 2. CUPONS FAVORITOS
    # ==========================================

    cupons_qs = (
        Cupom.objects
        .filter(favoritoscupons__usuario=request.user)
        .select_related("loja")
        .order_by("-favoritoscupons__criado_em")
    )

    cupons_paginacao = Paginator(cupons_qs, 4)
    cupons_favoritos = cupons_paginacao.get_page(
        request.GET.get("cupons_page")
    )

    # ==========================================
    # 3. PRODUTOS CURTIDOS
    # ==========================================

    produtos_qs = (
        Produto.objects
        .filter(curtidas__usuario=request.user)
        .order_by("-curtidas__criado_em")
    )

    produtos_paginacao = Paginator(produtos_qs, 4)
    produtos_page = produtos_paginacao.get_page(
        request.GET.get("produtos_page")
    )

    # Trabalhamos somente com os produtos da página atual.
    produtos_curtidos = list(produtos_page.object_list)

    # ==========================================
    # 4. OFERTAS ATIVAS DE CADA PRODUTO
    # ==========================================

    ofertas_por_produto = {}

    for oferta in (
        ofertas_ativas_qs()
        .filter(produto__in=produtos_curtidos)
        .order_by("preco_atual")
    ):
        ofertas_por_produto.setdefault(
            oferta.produto_id, []
        ).append(oferta)

    for produto in produtos_curtidos:

        produto.ofertas_ativas = ofertas_por_produto.get(
            produto.id, []
        )

        imagem = next(
            (o.image_url for o in produto.ofertas_ativas if o.image_url),
            None
        )

        if not imagem and produto.imagem:
            imagem = produto.imagem

        if not imagem:
            outra = (
                produto.ofertas
                .exclude(image_url="")
                .exclude(image_url__isnull=True)
                .first()
            )

            imagem = outra.image_url if outra else None

        produto.imagem_exibida = imagem

    # ==========================================
    # 5. RETORNO
    # ==========================================

    return render(request, "plataforma/favoritos.html", {
        "produtos_curtidos": produtos_curtidos,
        "produtos_paginacao": produtos_page,

        "ofertas_favoritas": ofertas_favoritas,
        "cupons_favoritos": cupons_favoritos,

        "total_ofertas_favoritas": ofertas_paginacao.count,
        "total_produtos_curtidos": produtos_paginacao.count,
        "total_cupons_favoritos": cupons_paginacao.count,

        **interacoes(request.user),
    })
