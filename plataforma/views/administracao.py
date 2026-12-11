### View que receberá funções de Crud dos models da plataforma
from datetime import date, datetime, time, timedelta
from functools import wraps
from zoneinfo import ZoneInfo

from django.contrib import messages
from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, Min, Q
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek, TruncYear
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST, require_GET
from ..models import Banner, Categoria, Cupom, Favorito, FavoritoCupom, LojaParceira, Oferta, Produto, Curtida, UsuarioReal, ClickOferta, ClickCupom, Visita
from django.core.paginator import Paginator


#########################################################
# CONSTANTES
#########################################################

TEMPLATE_PAINEL = "plataforma/adm/painel_adm.html"
TEMPLATE_INDEX = "plataforma/index.html"
TEMPLATE_LOGIN = "plataforma/login/login.html"
TEMPLATE_CADASTRO = "plataforma/login/cadastro.html"
TEMPLATE_CADASTRO_ETAPA2 = "plataforma/login/cadastroetapa2.html"


#########################################################
# PAINEL ADMINISTRATIVO
#########################################################

# =========================================================
# DASHBOARD
# =========================================================

# ---------------------------------------------------------
# Filtro de período do painel
# ---------------------------------------------------------

MESES_PT = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]

# (valor que vai na URL, texto mostrado no filtro)
PERIODOS_PAINEL = [
    ("hoje", "Hoje"),
    ("7d", "Últimos 7 dias"),
    ("30d", "Últimos 30 dias"),
    ("90d", "Últimos 90 dias"),
    ("12m", "Últimos 12 meses"),
    ("dia", "Escolher um dia"),
    ("mes", "Escolher um mês"),
    ("ano", "Escolher um ano"),
    ("tudo", "Todo o período"),
]
PERIODO_PADRAO = "30d"


def _inicio_do_dia(d):
    """Meia-noite do dia d, no fuso de São Paulo."""
    return datetime.combine(d, time.min, tzinfo=FUSO_GRAFICO)


def _intervalo_do_painel(periodo, dia_txt, mes_txt, ano_txt):
    """
    Transforma o filtro escolhido em (inicio, fim, rotulo, detalhe).

    - inicio entra na contagem; fim NÃO entra (é o começo do dia seguinte).
    - None em inicio/fim significa "sem limite" (todo o período).
    - Devolve None se o dia/mês/ano digitado for inválido.
    """
    hoje = timezone.now().astimezone(FUSO_GRAFICO).date()
    amanha = hoje + timedelta(days=1)

    if periodo == "hoje":
        return _inicio_do_dia(hoje), _inicio_do_dia(amanha), "Hoje", f"{hoje:%d/%m/%Y}"

    if periodo in ("7d", "30d", "90d"):
        dias = int(periodo[:-1])
        primeiro = hoje - timedelta(days=dias - 1)
        return (
            _inicio_do_dia(primeiro), _inicio_do_dia(amanha),
            f"Últimos {dias} dias", f"{primeiro:%d/%m/%Y} a {hoje:%d/%m/%Y}",
        )

    if periodo == "12m":
        meses = hoje.year * 12 + (hoje.month - 1) - 11
        primeiro = date(meses // 12, meses % 12 + 1, 1)
        return (
            _inicio_do_dia(primeiro), _inicio_do_dia(amanha),
            "Últimos 12 meses", f"{primeiro:%d/%m/%Y} a {hoje:%d/%m/%Y}",
        )

    if periodo == "dia":
        try:
            dia = date.fromisoformat(dia_txt)
        except (TypeError, ValueError):
            return None
        return (
            _inicio_do_dia(dia), _inicio_do_dia(dia + timedelta(days=1)),
            f"Dia {dia:%d/%m/%Y}", f"{dia:%d/%m/%Y}",
        )

    if periodo == "mes":
        try:
            ano, mes = (int(parte) for parte in (mes_txt or "").split("-"))
            primeiro = date(ano, mes, 1)
        except (TypeError, ValueError):
            return None
        proximo = _proximo_periodo(primeiro, "mes")
        ultimo = proximo - timedelta(days=1)
        return (
            _inicio_do_dia(primeiro), _inicio_do_dia(proximo),
            f"{MESES_PT[mes - 1].capitalize()} de {ano}",
            f"{primeiro:%d/%m/%Y} a {ultimo:%d/%m/%Y}",
        )

    if periodo == "ano":
        try:
            ano = int(ano_txt)
            primeiro = date(ano, 1, 1)
        except (TypeError, ValueError):
            return None
        proximo = date(ano + 1, 1, 1)
        return (
            _inicio_do_dia(primeiro), _inicio_do_dia(proximo),
            f"Ano de {ano}", f"01/01/{ano} a 31/12/{ano}",
        )

    return None, None, "Todo o período", "Desde o início da plataforma"


def _contar_no_periodo(queryset, campo_data, inicio, fim):
    filtros = {}
    if inicio is not None:
        filtros[f"{campo_data}__gte"] = inicio
    if fim is not None:
        filtros[f"{campo_data}__lt"] = fim
    return queryset.filter(**filtros).count()


@staff_member_required
def admin_dashboard(request):
    agora = timezone.now()
    hoje = agora.astimezone(FUSO_GRAFICO).date()

    periodo = request.GET.get("periodo", PERIODO_PADRAO)
    if periodo not in dict(PERIODOS_PAINEL):
        periodo = PERIODO_PADRAO

    intervalo = _intervalo_do_painel(
        periodo,
        request.GET.get("dia"),
        request.GET.get("mes"),
        request.GET.get("ano"),
    )
    filtro_invalido = intervalo is None
    if filtro_invalido:
        periodo = PERIODO_PADRAO
        intervalo = _intervalo_do_painel(periodo, None, None, None)
    inicio, fim, periodo_rotulo, periodo_detalhe = intervalo

    cliques_ofertas = _contar_no_periodo(ClickOferta.objects.all(), "criado_em", inicio, fim)
    cliques_cupons = _contar_no_periodo(ClickCupom.objects.all(), "criado_em", inicio, fim)
    favoritos_ofertas = _contar_no_periodo(Favorito.objects.all(), "criado_em", inicio, fim)
    favoritos_cupons = _contar_no_periodo(FavoritoCupom.objects.all(), "criado_em", inicio, fim)

    total_cliques_ofertas = ClickOferta.objects.count()
    total_cliques_cupons = ClickCupom.objects.count()
    total_favoritos_ofertas = Favorito.objects.count()
    total_favoritos_cupons = FavoritoCupom.objects.count()

    metricas_periodo = [
        {
            "icone": "fa-arrow-pointer",
            "titulo": "Cliques totais",
            "descricao": "em ofertas e cupons",
            "valor": cliques_ofertas + cliques_cupons,
            "detalhe": f"Ofertas: {cliques_ofertas} · Cupons: {cliques_cupons}",
            "geral": total_cliques_ofertas + total_cliques_cupons,
        },
        {
            "icone": "fa-eye",
            "titulo": "Visitas",
            "descricao": "acessos ao site (1 por navegador por dia)",
            "valor": _contar_no_periodo(Visita.objects.all(), "criado_em", inicio, fim),
            "detalhe": "",
            "geral": Visita.objects.count(),
        },
        {
            "icone": "fa-user-plus",
            "titulo": "Novos usuários",
            "descricao": "cadastros feitos",
            "valor": _contar_no_periodo(UsuarioReal.objects.all(), "date_joined", inicio, fim),
            "detalhe": "",
            "geral": UsuarioReal.objects.count(),
        },
        {
            "icone": "fa-thumbs-up",
            "titulo": "Curtidas",
            "descricao": "em produtos",
            "valor": _contar_no_periodo(Curtida.objects.all(), "criado_em", inicio, fim),
            "detalhe": "",
            "geral": Curtida.objects.count(),
        },
        {
            "icone": "fa-heart",
            "titulo": "Favoritos",
            "descricao": "ofertas e cupons favoritados",
            "valor": favoritos_ofertas + favoritos_cupons,
            "detalhe": f"Ofertas: {favoritos_ofertas} · Cupons: {favoritos_cupons}",
            "geral": total_favoritos_ofertas + total_favoritos_cupons,
        },
        {
            "icone": "fa-tags",
            "titulo": "Ofertas cadastradas",
            "descricao": "novas ofertas criadas",
            "valor": _contar_no_periodo(Oferta.objects.all(), "criado_em", inicio, fim),
            "detalhe": "",
            "geral": Oferta.objects.count(),
        },
    ]

    primeiro_registro = UsuarioReal.objects.aggregate(primeiro=Min("date_joined"))["primeiro"]
    primeiro_ano = primeiro_registro.astimezone(FUSO_GRAFICO).year if primeiro_registro else hoje.year

    ano_escolhido = int(request.GET["ano"]) if periodo == "ano" else hoje.year
    anos_disponiveis = list(range(hoje.year, primeiro_ano - 1, -1))
    if ano_escolhido not in anos_disponiveis:
        anos_disponiveis = sorted(anos_disponiveis + [ano_escolhido], reverse=True)

    contexto = {
        "periodo": periodo,
        "periodo_opcoes": PERIODOS_PAINEL,
        "periodo_rotulo": periodo_rotulo,
        "periodo_detalhe": periodo_detalhe,
        "filtro_invalido": filtro_invalido,
        "hoje_iso": hoje.isoformat(),
        "dia_escolhido": request.GET.get("dia") if periodo == "dia" else hoje.isoformat(),
        "mes_escolhido": request.GET.get("mes") if periodo == "mes" else hoje.strftime("%Y-%m"),
        "ano_escolhido": ano_escolhido,
        "anos_disponiveis": anos_disponiveis,
        "metricas_periodo": metricas_periodo,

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
        "total_favoritos": total_favoritos_ofertas,
        "total_clicks": total_cliques_ofertas + total_cliques_cupons,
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