from django.urls import path
from django.contrib.auth import views as auth_views
from django.contrib.auth.views import LogoutView
from django.views.generic import RedirectView
from .views import administracao, crud, interacoes, paginas_publicas
#from .views.paginas_publicas import home, ofertas, ofertas_recomendadas, ofertas_ativas_qs 
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    # Público
    path("", paginas_publicas.home, name="index"),
    path("login/", interacoes.login_view, name="login"),
    path("cadastro/", interacoes.cadastro_etapa1, name="cadastro"),
    path('cadastro/etapa2/', interacoes.cadastro_etapa2, name='cadastro_etapa2'),

    # Esqueceu senha
    path('esqueci-senha/', auth_views.PasswordResetView.as_view(template_name='plataforma/login/esqueceu_senha.html'), name='password_reset'),
    path('esqueci-senha/enviado/', auth_views.PasswordResetDoneView.as_view(template_name='plataforma/login/confirm_email.html'), name='password_reset_done'),
    path('resetar-senha/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(template_name='plataforma/login/confirm_senha.html'), name='password_reset_confirm'),
    path('resetar-senha/concluido/', auth_views.PasswordResetCompleteView.as_view(template_name='plataforma/login/senha_concluida.html'), name='password_reset_complete'),


    # Busca na home page
    path('buscar/', paginas_publicas.home, name='buscar_ofertas'),


    # Cliques, votos e favoritos
    path("ir/<int:pk>/", interacoes.ir_para_oferta, name="ir_para_oferta"),
    path("ofertas/<int:pk>/votar/", interacoes.votar_oferta, name="votar_oferta"),
    path("ofertas/<int:pk>/favoritar/", interacoes.favoritar_oferta, name="favoritar_oferta"),
    path("produtos/<int:pk>/descurtir/", interacoes.descurtir_produto, name="descurtir_produto"),
    path("cupons/<int:pk>/copiar/", interacoes.registrar_copia_cupom, name="registrar_copia_cupom"),
    path("cupons/<int:pk>/favoritar/", interacoes.favoritar_cupom, name="favoritar_cupom"),
    path("favoritos/", paginas_publicas.favoritos, name="favoritos"),

    #conta
    
    path("minhaConta/<int:id>", paginas_publicas.minha_conta, name="minha_conta"),
    path('editarPerfil', crud.editar_perfil, name="editar_perfil"),

    #ofertas e cupons
    path("ofertas/", paginas_publicas.ofertas, name="ofertas"),
    path("cupons/", paginas_publicas.cupons, name="cupons"),

    #suporte
    path("suporte/", crud.suporte, name="suporte"),

    # Painel administrativo
    path("adm/", administracao.admin_dashboard, name="painel_adm"),
    path("adm/grafico/", administracao.dados_grafico_adm, name="dados_grafico_adm"),
    path("adm/usuarios/", administracao.adm_usuarios, name="usuarios_adm"),
    path("adm/usuarios/<int:id>/permissao/", crud.alterar_permissao_usuario, name="alterar_permissao_usuario"),

    # ofertas adm
    path("adm/ofertas/", administracao.ofertas_adm, name="ofertas_adm"),
    path("adm/ofertas/cadastrar", crud.cadastrar_editar_oferta, name="cadastrar_oferta"),
    path("adm/ofertas/editar/<int:id>", crud.cadastrar_editar_oferta, name="editar_oferta"),
    path("adm/ofertas/<int:id>/excluir/", crud.excluir_oferta, name="excluir_oferta"),

    # cupons adm
    path("adm/cupons/", administracao.cupons_adm, name="cupons_adm"),
    path("adm/cupons/cadastrar", crud.cadastrar_editar_cupom, name="cadastrar_cupom"),
    path("adm/cupons/editar/<int:id>", crud.cadastrar_editar_cupom, name="editar_cupom"),
    path("adm/cupons/<int:id>/excluir/",crud.excluir_cupom, name="excluir_cupom"),

    # produtos e curtidas adm
    path("adm/produtos/", administracao.produtos_adm, name="produtos_adm"),
    path("adm/produtos/<int:id>/curtidas/", administracao.curtidas_produto_adm, name="curtidas_produto_adm"),
    path("adm/produtos/<int:id>/excluir/", administracao.excluir_produto_adm, name="excluir_produto_adm"),

    #categorias adm
    path("adm/categorias/", administracao.categorias_adm, name="categorias_adm"),
    path("adm/categorias/cadastrar", crud.cadastrar_editar_categoria, name="cadastrar_categoria"),
    path("adm/categorias/editar/<int:id>", crud.cadastrar_editar_categoria, name="editar_categoria"),
    path("adm/categorias/<int:id>/excluir/", crud.excluir_categoria, name="excluir_categoria"),
    
    # lojas adm
    path("adm/lojas/", administracao.lojas_adm, name="lojas_adm"),
    path("adm/lojas/cadastrar/", crud.cadastrar_editar_loja, name="cadastrar_loja"),
    path("adm/lojas/editar/<int:id>/", crud.cadastrar_editar_loja, name="editar_loja"),
    path("adm/lojas/<int:id>/excluir/", crud.excluir_loja, name="excluir_loja"),

    # banners adm
    path("adm/banners/", administracao.banners_adm, name="banners_adm"),
    path("adm/banners/cadastrar/", crud.cadastrar_editar_banner, name="cadastrar_banner"),
    path("adm/banners/editar/<int:id>/", crud.cadastrar_editar_banner, name="editar_banner"),
    path("adm/banners/<int:id>/excluir/", crud.excluir_banner, name="excluir_banner"),


    path("ofertas/relampago/",paginas_publicas.ofertas,{"tipo": "relampago"}, name="ofertas_relampago",),
    path("ofertas/destaque/", paginas_publicas.ofertas, {"tipo": "destaque"}, name="ofertas_destaque"),
    path("ofertas/recomendados/", paginas_publicas.ofertas, {"tipo": "recomendados"}, name="ofertas_recomendados"),
    path("promocoes/", RedirectView.as_view(pattern_name="ofertas", permanent=True)),

    path("logout/", LogoutView.as_view(next_page="/"), name="logout"),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )