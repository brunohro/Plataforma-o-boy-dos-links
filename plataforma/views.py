#########################################################
# IMPORTS
#########################################################

from datetime import date, timedelta
from functools import wraps
from zoneinfo import ZoneInfo

from django.contrib import messages
from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek, TruncYear
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST, require_GET
from .forms import CadastroEtapa1Form, CadastroEtapa2Form, OfertaForm, CategoriaForm, LojaParceiraForm, CupomForm, BannerForm
from .models import Banner, Categoria, Cupom, Favorito, LojaParceira, Oferta, Produto, Curtida, UsuarioReal, ClickOferta, ClickCupom, FavoritoCupom, Visita
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.paginator import Paginator
from django.utils.http import url_has_allowed_host_and_scheme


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
from .models import Oferta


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


#########################################################
# INTERAÇÕES DO USUÁRIO (VOTOS / FAVORITOS / CLICKS)
#########################################################

# =========================================================
# CLICKS E CÓPIAS
# =========================================================

@require_POST
def registrar_copia_cupom(request, pk):
    """Conta uma cópia do cupom (usuário logado ou anônimo)."""
    cupom = get_object_or_404(Cupom, pk=pk)

    usuario = request.user if request.user.is_authenticated else None
    ClickCupom.objects.create(usuario=usuario, cupom=cupom)

    return JsonResponse({"usos": cupom.clicks_registros_cupons.count()})


@require_GET
def ir_para_oferta(request, pk):
    oferta = get_object_or_404(Oferta, pk=pk)

    usuario = request.user if request.user.is_authenticated else None
    ClickOferta.objects.create(usuario=usuario, oferta=oferta)

    return redirect(oferta.link_afiliado)


# =========================================================
# VOTOS
# =========================================================

@require_POST
def votar_oferta(request, pk):
    """Curtir / descurtir. A curtida fica no PRODUTO da oferta, não na oferta."""
    if not request.user.is_authenticated:
        return redirect("login")

    oferta = get_object_or_404(Oferta, pk=pk)

    if oferta.produto_id is None:
        oferta.save()

    curtida, criada = Curtida.objects.get_or_create(usuario=request.user, produto=oferta.produto)
    if not criada:
        curtida.delete()

    voltar = request.META.get("HTTP_REFERER", "/")
    return redirect(f"{voltar}#oferta-{oferta.pk}")


@require_POST
def descurtir_produto(request, pk):
    """Remove a curtida direto pelo PRODUTO (funciona mesmo sem nenhuma oferta ativa)."""
    if not request.user.is_authenticated:
        return redirect("login")

    Curtida.objects.filter(usuario=request.user, produto_id=pk).delete()
    return redirect("favoritos")


@require_POST
def favoritar_oferta(request, pk):
    if not request.user.is_authenticated:
        return redirect("login")

    oferta = get_object_or_404(Oferta, pk=pk)

    favorito, criado = Favorito.objects.get_or_create(usuario=request.user, oferta=oferta)
    if not criado:
        favorito.delete()

    voltar = request.META.get("HTTP_REFERER", "/")
    return redirect(f"{voltar}#oferta-{oferta.pk}")


@require_POST
def favoritar_cupom(request, pk):
    if not request.user.is_authenticated:
        return redirect("login")

    cupom = get_object_or_404(Cupom, pk=pk)

    favorito, criado = FavoritoCupom.objects.get_or_create(usuario=request.user, cupom=cupom)
    if not criado:
        favorito.delete()

    voltar = request.META.get("HTTP_REFERER", "/")
    return redirect(f"{voltar}#cupom-{cupom.pk}")


#########################################################
# LOGIN E CADASTRO
#########################################################

@conta_visita
def login_view(request):
    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            return redirect("index")
            
    else:
        form = AuthenticationForm()
    return render(request, TEMPLATE_LOGIN, {"form": form})


@conta_visita
def cadastro_etapa1(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = CadastroEtapa1Form(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Conta criada com sucesso!")
            return redirect("index")
    else:
        form = CadastroEtapa1Form()

    return render(request, TEMPLATE_CADASTRO, {"form": form})

@login_required
@conta_visita
def cadastro_etapa2(request):
    if request.method == "POST":
        form = CadastroEtapa2Form(request.POST, instance=request.user)
        if form.is_valid():
            user = form.save(commit=False)
            user.cadastro_completo = True
            user.save()
            messages.success(request, "Dados complementares salvos com sucesso!")
            return redirect("index")
    else:
        form = CadastroEtapa2Form(instance=request.user)

    return render(request, TEMPLATE_CADASTRO_ETAPA2, {"form": form})


#########################################################
# PAINEL ADMINISTRATIVO
#########################################################

# =========================================================
# DASHBOARD
# =========================================================

@staff_member_required
def admin_dashboard(request):
    agora = timezone.now()

    contexto = {
        "total_usuarios": UsuarioReal.objects.count(),
        "total_ofertas": Oferta.objects.count(),
        "total_lojas": LojaParceira.objects.count(),
        "total_categorias": Categoria.objects.count(),
        "total_cupons_ativos": Cupom.objects.filter(
            ativo=True, data_validade__gte=agora
        ).count(),
        "total_banners": Banner.objects.count(),
        "total_destaques": Oferta.objects.filter(is_destaque=True).count(),
        "total_relampago": Oferta.objects.filter(is_relampago=True).count(),
        "total_com_cupom": Oferta.objects.filter(cupom__isnull=False).count(),
        "total_curtidas": Curtida.objects.count(),
        "total_favoritos": Favorito.objects.count(),
        "total_clicks": ClickOferta.objects.count() + ClickCupom.objects.count(),
        "ofertas": (
            Oferta.objects
            .select_related("loja", "categoria", "cupom")
            .order_by("-data_inicio")
        ),
        "ofertas_recentes": (
            Oferta.objects
            .select_related("loja", "categoria", "cupom")
            .order_by("-criado_em")[:10]
        ),
    }

    return render(request, TEMPLATE_PAINEL, contexto)


# =========================================================
# GRÁFICO DO PAINEL (VISITAS E CLIQUES)
# =========================================================

try:
    FUSO_GRAFICO = ZoneInfo("America/Sao_Paulo")
except Exception:
    FUSO_GRAFICO = timezone.get_current_timezone()

AGRUPAMENTOS = {
    "dia": TruncDay,
    "semana": TruncWeek,
    "mes": TruncMonth,
    "ano": TruncYear,
}
PERIODOS_VALIDOS = (7, 15, 30, 90, 365)


def _inicio_do_periodo(d, agrupar):
    """Primeiro dia do bloco (dia, semana, mês ou ano) que contém a data d."""
    if agrupar == "semana":
        return d - timedelta(days=d.weekday())
    if agrupar == "mes":
        return d.replace(day=1)
    if agrupar == "ano":
        return d.replace(month=1, day=1)
    return d


def _proximo_periodo(d, agrupar):
    if agrupar == "semana":
        return d + timedelta(days=7)
    if agrupar == "mes":
        return date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    if agrupar == "ano":
        return date(d.year + 1, 1, 1)
    return d + timedelta(days=1)


def _rotulo(d, agrupar):
    if agrupar == "mes":
        return d.strftime("%m/%Y")
    if agrupar == "ano":
        return d.strftime("%Y")
    return d.strftime("%d/%m")


def _contar_por_periodo(queryset, trunc, desde):
    linhas = (
        queryset
        .filter(criado_em__gte=desde)
        .annotate(periodo=trunc("criado_em", tzinfo=FUSO_GRAFICO))
        .values("periodo")
        .annotate(total=Count("id"))
        .order_by("periodo")
    )
    return {linha["periodo"].date(): linha["total"] for linha in linhas}


@staff_member_required
@require_GET
def dados_grafico_adm(request):
    """JSON com as séries de visitas e cliques usadas pelo gráfico do painel."""
    try:
        dias = int(request.GET.get("dias", 30))
    except ValueError:
        dias = 30
    if dias not in PERIODOS_VALIDOS:
        dias = 30

    agrupar = request.GET.get("agrupar", "dia")
    if agrupar not in AGRUPAMENTOS:
        agrupar = "dia"
    trunc = AGRUPAMENTOS[agrupar]

    hoje = timezone.now().astimezone(FUSO_GRAFICO).date()
    desde_data = hoje - timedelta(days=dias - 1)
    desde = timezone.now() - timedelta(days=dias)

    visitas = _contar_por_periodo(Visita.objects.all(), trunc, desde)
    cliques_ofertas = _contar_por_periodo(ClickOferta.objects.all(), trunc, desde)
    cliques_cupons = _contar_por_periodo(ClickCupom.objects.all(), trunc, desde)

    labels, serie_visitas, serie_cliques = [], [], []
    atual = _inicio_do_periodo(desde_data, agrupar)
    while atual <= hoje:
        labels.append(_rotulo(atual, agrupar))
        serie_visitas.append(visitas.get(atual, 0))
        serie_cliques.append(cliques_ofertas.get(atual, 0) + cliques_cupons.get(atual, 0))
        atual = _proximo_periodo(atual, agrupar)

    return JsonResponse({
        "labels": labels,
        "visitas": serie_visitas,
        "cliques": serie_cliques,
    })


# =========================================================
# LISTAGENS (ADM)
# =========================================================

@staff_member_required
def adm_usuarios(request):
    busca = request.GET.get('q', '').strip()
    usuarios = UsuarioReal.objects.order_by("-date_joined")

    if busca:
        usuarios = usuarios.filter(
            Q(username__icontains=busca) |
            Q(nome_completo__icontains=busca) |
            Q(email__icontains=busca) |
            Q(telefone__icontains=busca)
        )
    paginator = Paginator(usuarios, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, "plataforma/adm/usuarios_adm.html", {"usuarios": usuarios, "page_obj": page_obj, "eh_superadmin": request.user.is_superuser,})


@staff_member_required
def ofertas_adm(request):
    busca = request.GET.get('q', '').strip()
    lista = (
        Oferta.objects
        .select_related("loja", "categoria", "cupom")
        .order_by("-criado_em")
    )

    if busca:
        lista = lista.filter(nome_produto__icontains=busca)

    paginator = Paginator(lista, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, "plataforma/adm/ofertas_adm.html", {"ofertas": page_obj, "page_obj": page_obj})


@staff_member_required
def lojas_adm(request):
    busca = request.GET.get('q', '').strip()
    lojas = LojaParceira.objects.all().order_by('nome')

    if busca:
        lojas = lojas.filter(nome__icontains=busca)

    paginator = Paginator(lojas, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'lojas': page_obj,
        'page_obj': page_obj,
    }

    return render(request, 'plataforma/adm/lojas_adm.html', context)


@staff_member_required
def categorias_adm(request):
    busca = request.GET.get('q', '').strip()
    categorias = Categoria.objects.order_by("nome")

    if busca:
        categorias = categorias.filter(nome__icontains=busca)

    paginator = Paginator(categorias, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, "plataforma/adm/categorias_adm.html", {"categorias": page_obj, "page_obj": page_obj})


@staff_member_required
def produtos_adm(request):
    """Lista os produtos com o total de ofertas e de curtidas de cada um."""
    busca = request.GET.get('q', '').strip()
    produtos = (
        Produto.objects
        .annotate(
            total_curtidas=Count("curtidas", distinct=True),
            total_ofertas=Count("ofertas", distinct=True),
        )
        .order_by("-total_curtidas", "nome")
    )

    if busca:
        produtos = produtos.filter(nome__icontains=busca)

    paginator = Paginator(produtos, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    for produto in page_obj:
        oferta = (
            produto.ofertas
            .exclude(image_url="")
            .exclude(image_url__isnull=True)
            .first()
        )
        produto.imagem_exibida = oferta.image_url if oferta else produto.imagem

    return render(request, "plataforma/adm/produtos_adm.html", {"produtos": page_obj, "page_obj": page_obj})


@staff_member_required
@require_POST
def excluir_produto_adm(request, id):
    """Deleta o produto, as curtidas dele e todas as ofertas ligadas a ele."""
    produto = get_object_or_404(Produto, id=id)
    nome = produto.nome
    total_ofertas = produto.ofertas.count()

    produto.ofertas.all().delete()
    produto.delete()

    messages.success(
        request,
        f'Produto "{nome}" excluído com sucesso, junto com {total_ofertas} oferta(s).'
    )
    return redirect("produtos_adm")


@staff_member_required
def curtidas_produto_adm(request, id):
    """Mostra quais usuários curtiram um produto."""
    produto = get_object_or_404(Produto, id=id)
    busca = request.GET.get('q', '').strip()
    curtidas = produto.curtidas.select_related("usuario").order_by("-criado_em")

    if busca:
        curtidas = curtidas.filter(
            Q(usuario__nome_completo__icontains=busca) |
            Q(usuario__username__icontains=busca) |
            Q(usuario__email__icontains=busca)
        )

    paginator = Paginator(curtidas, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, "plataforma/adm/curtidas_produto_adm.html", {
        "produto": produto,
        "curtidas": page_obj,
        "page_obj": page_obj,
    })


@staff_member_required
def cupons_adm(request):
    busca = request.GET.get('q', '').strip()
    cupons = (
        Cupom.objects
        .select_related("loja")
        .annotate(total_usos=Count("clicks_registros_cupons"))
        .order_by("-data_validade")
    )
    if busca:
        cupons = cupons.filter(codigo__icontains=busca)
    paginator = Paginator(cupons, 10)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, "plataforma/adm/cupons_adm.html", {"cupons": page_obj, "page_obj": page_obj})


#########################################################
# CRUD (ADM)
#########################################################

# =========================================================
# CRUD DE OFERTAS
# =========================================================
@staff_member_required
def cadastrar_editar_oferta(request, id=None):
    lojas = LojaParceira.objects.all()
    categorias = Categoria.objects.all()
    cupons = Cupom.objects.all()

    oferta = get_object_or_404(Oferta, id=id) if id else None

    if request.method == 'POST':
        form = OfertaForm(request.POST, request.FILES, instance=oferta)

        if form.is_valid():
            form.save()

            if oferta:
                messages.success(request, 'Oferta atualizada com sucesso!')
            else:
                messages.success(request, 'Oferta cadastrada com sucesso!')

            return redirect('ofertas_adm')

    else:
        form = OfertaForm(instance=oferta)

    context = {
        'form': form,
        'lojas': lojas,
        'categorias': categorias,
        'cupons': cupons,
        'oferta': oferta,
        'modo_edicao': oferta is not None
    }

    return render(request, "plataforma/adm/forms/form_oferta.html", context)


@staff_member_required
@require_POST
def excluir_oferta(request, id):
    oferta = get_object_or_404(Oferta, id=id)
    nome = oferta.nome_produto
    oferta.delete()

    messages.success(request, f'Oferta "{nome}" excluída com sucesso!')
    return redirect("ofertas_adm")


# =========================================================
# CRUD CATEGORIAS
# =========================================================
@staff_member_required
def cadastrar_editar_categoria(request, id=None):
    categoria = get_object_or_404(Categoria, id=id) if id else None

    if request.method == 'POST':
        form = CategoriaForm(request.POST, request.FILES, instance=categoria)

        if form.is_valid():
            form.save()

            if categoria:
                messages.success(request, "Categoria Atualizada com sucesso!")
            else:
                messages.success(request, "Categoria Cadastrada com sucesso!")

            return redirect('categorias_adm')

    else: 
        form = CategoriaForm(instance=categoria)

    context = {
        'form': form,
        'categoria': categoria,
        'modo_edicao': categoria is not None
    }

    return render(request, "plataforma/adm/forms/form_categoria.html", context)


@staff_member_required
@require_POST
def excluir_categoria(request, id):
    categoria = get_object_or_404(Categoria, pk=id)
    nome = categoria.nome
    categoria.delete()

    messages.success(request, f'Categoria "{nome}" excluída com sucesso!')
    return redirect("categorias_adm")


# =========================================================
# CRUD LOJAPARCEIRA
# =========================================================
@staff_member_required
def cadastrar_editar_loja(request, id=None):
    loja = get_object_or_404(LojaParceira, id=id) if id else  None

    if request.method == 'POST':
        form = LojaParceiraForm(request.POST, request.FILES, instance=loja)

        if form.is_valid():
            form.save()

            if loja:
                messages.success(request, "Loja Atualizada com sucesso!")
            else:
                messages.success(request, "Loja Cadastrada com sucesso!")

            return redirect('lojas_adm')

    else:
        form = LojaParceiraForm(instance=loja)

    context = {
        'form': form,
        'loja': loja,
        'modo_edicao': loja is not None
    }

    return render(request, "plataforma/adm/forms/form_loja.html", context)


@staff_member_required
@require_POST
def excluir_loja(request, id):
    loja = get_object_or_404(LojaParceira, id=id)
    nome = loja.nome
    loja.delete()

    messages.success(request, f'Loja "{nome}" excluída com sucesso!')
    return redirect("lojas_adm")


# =========================================================
# CRUD CUPOM ADM
# =========================================================

@staff_member_required
def cadastrar_editar_cupom(request, id=None):
    lojas = LojaParceira.objects.all()

    cupom = get_object_or_404(Cupom, id=id) if id else None

    if request.method == 'POST':
        form = CupomForm(request.POST, instance=cupom)

        if form.is_valid():
            form.save()

            if cupom:
                messages.success(request, "Cupom Atualizado com sucesso!")
            else:
                messages.success(request, "Cupom Cadastrado com sucesso!")

            return redirect('cupons_adm')
    else:
        form = CupomForm(instance=cupom)

    context = {
        'form': form,
        'lojas': lojas,
        'cupom': cupom,
        'modo_edicao': cupom is not None
    }

    return render(request, "plataforma/adm/forms/form_cupom.html", context)
    

@staff_member_required
@require_POST
def excluir_cupom(request, id):
    cupom = get_object_or_404(Cupom, id=id)
    codigo = cupom.codigo
    cupom.delete()

    messages.success(request, f'Cupom "{codigo}" excluído com sucesso!')
    return redirect("cupons_adm")

# =========================================================
# CRUD BANNERS ADM
# =========================================================

@staff_member_required
def banners_adm(request):

    banners = Banner.objects.all()

    busca = request.GET.get('q', '')

    if busca:
        banners = banners.filter(
            Q(titulo__icontains=busca) |
            Q(descricao__icontains=busca)
        )

    banners = banners.order_by('ordem', '-criado_em')

    paginator = Paginator(banners, 10)

    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'banners': page_obj,
        'page_obj': page_obj,
    }

    return render(
        request,
        'plataforma/adm/banners_adm.html',
        context
    )

@staff_member_required
def cadastrar_editar_banner(request, id=None):
    banner = get_object_or_404(Banner, id=id) if id else None

    if request.method == 'POST':
        form = BannerForm(request.POST, request.FILES, instance=banner)

        if form.is_valid():
            form.save()

            messages.success(request, 'Banner cadastrado com sucesso!')

            return redirect('banners_adm')

    else:
        form = BannerForm(instance=banner)

    context = {
        'form': form,
        'modo_edicao': bool(id)
    }

    return render(
        request,
        'plataforma/adm/forms/form_banner.html',
        context
    )


@staff_member_required
@require_POST
def excluir_banner(request, id):

    banner = get_object_or_404(Banner, id=id)

    titulo = banner.titulo

    banner.delete()

    messages.success(
        request,
        f'Banner "{titulo}" excluído com sucesso!'
    )
    return redirect('banners_adm')


# =========================================================
# CRUD USUÁRIO
# =========================================================

def usuarios_adm(request):
    usuarios = UsuarioReal.filter(is_active=True).order_by("nome")

    return render(request, "plataforma/adm/usuarios_adm.html", {"usuarios": usuarios})


@staff_member_required
@require_POST
def alterar_permissao_usuario(request, id):
    destino = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(
        destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        destino = "usuarios_adm"

    if not request.user.is_superuser:
        messages.error(request, "Apenas superadministradores podem alterar permissões.")
        return redirect(destino)

    alvo = get_object_or_404(UsuarioReal, pk=id)
    acao = request.POST.get("acao")

    if alvo.pk == request.user.pk:
        messages.error(request, "Você não pode alterar a sua própria permissão.")
    elif alvo.is_superuser:
        messages.error(request, "Superadministradores não podem ser alterados por aqui.")
    elif acao == "promover":
        if not alvo.is_active:
            messages.error(request, f'"{alvo.username}" está inativo e não pode ser promovido.')
        elif alvo.is_staff:
            messages.info(request, f'"{alvo.username}" já é administrador.')
        else:
            alvo.is_staff = True
            alvo.save(update_fields=["is_staff"])
            messages.success(request, f'"{alvo.username}" agora é administrador.')
    elif acao == "remover":
        if not alvo.is_staff:
            messages.info(request, f'"{alvo.username}" já é um usuário comum.')
        else:
            alvo.is_staff = False
            alvo.save(update_fields=["is_staff"])
            messages.success(request, f'"{alvo.username}" voltou a ser usuário comum.')
    else:
        messages.error(request, "Ação inválida.")

    return redirect(destino)

#suporte 

def suporte(request):
    return render(request, "plataforma/suporte.html")


#nosso time
# Para atualizar a página, basta editar as listas abaixo.
# "foto" é opcional (caminho dentro de static/, ex.: "images/time/maria.jpg");
# sem foto, a página mostra as iniciais do nome.
ORIENTADORA = {
    "nome": "Profª Me. Beatriz Soares",
    "cargo": "Docente orientadora",
    "descricao": "Orientação do projeto na disciplina de Análise e Projeto Orientado a Objetos (APOO).",
    "foto": "",
    "linkedin": "",
}

MEMBROS_TIME = [
    {
        "nome": "JV",
        "cargo": "Back-end",
        "descricao": "Escreva aqui uma frase curta sobre o que esta pessoa fez no projeto.",
        "foto": "images/time/jv.jpeg",
        "github": "",
        "linkedin": "",
    },
    {
        "nome": "Savio Rodrigues",
        "cargo": "Back-end",
        "descricao": "Amo meu chefinho.",
        "foto": "images/time/savio-bronks.jpeg",
        "github": "",
        "linkedin": "",
    },
    {
        "nome": "Bruno Henrique",
        "cargo": "Front-end",
        "descricao": "Escreva aqui uma frase curta sobre o que esta pessoa fez no projeto.",
        "foto": "images/time/bruno-henrique.jpeg",
        "github": "",
        "linkedin": "",
    },
    {
        "nome": "João Pedro ",
        "cargo": "front-end",
        "descricao": "Escreva aqui uma frase curta sobre o que esta pessoa fez no projeto.",
        "foto": "images/time/joao-pedro-ful-strak.jpg",
        "github": "",
        "linkedin": "",
    },
]


def nosso_time(request):
    return render(request, "plataforma/nosso_time.html", {
        "orientadora": ORIENTADORA,
        "membros": MEMBROS_TIME,
    })


#editar dados do usuário
@login_required
def editar_perfil(request):
    usuario = request.user

    if request.method == 'POST':
        form1 = CadastroEtapa1Form(request.POST, instance=usuario, edicao=True)
        form2 = CadastroEtapa2Form(request.POST, instance=usuario)

        if form1.is_valid() and form2.is_valid():
            form1.save()
            form2.save()

            update_session_auth_hash(request, usuario)

            messages.success(request, "Dados atualizados com sucesso!")
            return redirect("minha_conta", id=usuario.id)
    
    else:
        form1 = CadastroEtapa1Form(instance=usuario, edicao=True)
        form2 = CadastroEtapa2Form(instance=usuario)

    return render(request, "plataforma/editar_perfil.html", {
        'form1': form1,
        'form2': form2
    })
