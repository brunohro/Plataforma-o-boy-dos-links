from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from ..forms import CadastroEtapa1Form, CadastroEtapa2Form, OfertaForm, CategoriaForm, LojaParceiraForm, CupomForm, BannerForm
from ..models import Banner, Categoria, Cupom, LojaParceira, Oferta, UsuarioReal
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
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
    }
    )