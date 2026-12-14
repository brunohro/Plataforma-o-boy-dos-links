### View que receberá as interações do usuário, como votos, curtidas e etc...
#########################################################
# IMPORTS
#########################################################
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_GET
from ..forms import CadastroEtapa1Form, CadastroEtapa2Form
from ..models import Cupom, Favorito, Oferta, Curtida, ClickOferta, ClickCupom, FavoritoCupom
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from .funcoes_auxiliares import conta_visita
from django.contrib.auth import login


#########################################################
# CONSTANTES
#########################################################

TEMPLATE_PAINEL = "plataforma/adm/painel_adm.html"
TEMPLATE_INDEX = "plataforma/index.html"
TEMPLATE_LOGIN = "plataforma/login/login.html"
TEMPLATE_CADASTRO = "plataforma/login/cadastro.html"
TEMPLATE_CADASTRO_ETAPA2 = "plataforma/login/cadastroetapa2.html"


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
            messages.success(request, "Para ter acesso a mais ofertas, complete seu cadastro! 1/2")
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
