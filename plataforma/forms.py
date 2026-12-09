from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import UsuarioReal, Categoria, Oferta, LojaParceira, Cupom, Banner


def validar_nome(nome):
    if len(nome.strip()) < 3:
        raise forms.ValidationError(
            'O campo deve possuir pelo menos 3 caracteres!'
        )
    
    if not any(letra.isalpha() for letra in nome):
        raise forms.ValidationError(
            'O campo deve conter letras!'
        )
    
    return nome


class CadastroEtapa1Form(UserCreationForm):
    class Meta:
        model = UsuarioReal
        fields = [
            "username",
            "email"
        ]

    def __init__(self, *args, edicao=False, **kwargs):
        super().__init__(*args, **kwargs)

        self.edicao = edicao

        if edicao:
            self.fields["password1"].required = False
            self.fields["password2"].required = False

    def clean(self):
        cleaned_data = super().clean()

        senha1 = cleaned_data.get("password1")
        senha2 = cleaned_data.get("password2")

        if not senha1 and not senha2:
            return cleaned_data

        return cleaned_data

    def clean_username(self):
        username = self.cleaned_data.get("username")

        if self.edicao:
            usuario_existente = UsuarioReal.objects.filter(
                username=username
            ).exclude(pk=self.instance.pk)

            if usuario_existente.exists():
                raise forms.ValidationError(
                    "Este nome de usuário já está em uso."
                )

        return username

    def save(self, commit=True):
        if not self.edicao:
            return super().save(commit)

        usuario = super(UserCreationForm, self).save(commit=False)

        senha = self.cleaned_data.get("password1")

        if senha:
            usuario.set_password(senha)

        if commit:
            usuario.save()

        return usuario

    
class CadastroEtapa2Form(forms.ModelForm):
    class Meta:
        model = UsuarioReal
        fields = [
            "nome_completo",
            "telefone",
            "data_nascimento",
            "sexo"
        ]

        widgets = {
            'data_nascimento': forms.DateInput(
            attrs={'type': 'date'},
            format='%Y-%m-%d'
            )
        }


    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nome_completo"].widget.attrs["placeholder"] = "Digite seu nome completo (opcional)"
        self.fields["telefone"].widget.attrs["placeholder"] = "Digite seu telefone"
        self.fields['sexo'].widget.attrs['class'] = 'form-select'


class OfertaForm(forms.ModelForm):
    class Meta:
        model = Oferta
        fields = [
            "nome_produto",
            "loja",
            "categoria",
            "cupom",
            "link_afiliado",
            "image_url",
            "descricao",
            "is_destaque",
            "is_relampago",
            "preco_anterior",
            "preco_atual",
            "data_fim",
            "ativo",
        ]
        widgets = {
        'descricao': forms.Textarea(attrs={'rows': 4}),
        "image_url": forms.ClearableFileInput(attrs={"class": "form-control", "accept": "image/*"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['nome_produto'].widget.attrs['placeholder'] = 'Ex: Tênis de corrida masculino'
        self.fields['link_afiliado'].widget.attrs['placeholder'] = 'https://...'
        self.fields['descricao'].widget.attrs['placeholder'] = 'Descrição da oferta...'

        self.fields['nome_produto'].widget.attrs['class'] = 'form-control'
        self.fields['loja'].widget.attrs['class'] = 'form-select'
        self.fields['categoria'].widget.attrs['class'] = 'form-select'
        self.fields['descricao'].widget.attrs['class'] = 'form-control'
        self.fields['link_afiliado'].widget.attrs['class'] = 'form-control'
        self.fields['image_url'].widget.attrs['class'] = 'form-control'
        self.fields['cupom'].widget.attrs['class'] = 'form-select'
        self.fields['is_destaque'].widget.attrs['class'] = 'form-check-input'
        self.fields['is_relampago'].widget.attrs['class'] = 'form-check-input'
        self.fields['ativo'].widget.attrs['class'] = 'form-check-input'
        self.fields['preco_atual'].widget.attrs['class'] = 'oferta-input'
        self.fields['preco_atual'].widget.attrs['placeholder'] = 'Ex.: 99.90'
        self.fields['preco_anterior'].widget.attrs['class'] = 'oferta-input'
        self.fields['preco_anterior'].widget.attrs['placeholder'] = 'Ex.: 149.90'
        self.fields['cupom'].empty_label = 'Nenhum cupom'
        self.fields['categoria'].empty_label = 'Selecione uma categoria'

    def clean_nome_produto(self):
        nome = self.cleaned_data.get('nome_produto')
        return validar_nome(nome)

    def clean_preco_atual(self):
        preco = self.cleaned_data.get('preco_atual')

        if  preco <= 0:
            raise forms.ValidationError(
                'O preço atual deve ser maior que zero!'
            )

        return preco


class CategoriaForm(forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ["nome", "icone_imagem"]
        widgets = {
            "nome": forms.TextInput(attrs={"class": "form-control", "placeholder": "Nome da categoria"}),
            "icone_imagem": forms.ClearableFileInput(attrs={"class": "form-control", "accept": "image/*"}),
        }

    def clean_nome(self):
        nome = self.cleaned_data.get('nome')
        if not nome.isalpha():
            raise forms.ValidationError('Apenas letras são permitidas.', code='invalid')

        return validar_nome(nome)

class LojaParceiraForm(forms.ModelForm):
    class Meta:
        model = LojaParceira
        fields = ["nome", "logo_imagem", "verificado"]
        widgets = {
            "logo_imagem": forms.ClearableFileInput(attrs={"class": "form-control", "accept": "image/*"}),
        }

    def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)

            self.fields["nome"].widget.attrs['placeholder'] = 'Ex: Mercado Livre'
            self.fields['logo_imagem'].widget.attrs['placeholder'] = 'https://...imagem.jpeg'
            self.fields['verificado'].widget.attrs['class'] = 'form-check-input'

    def clean_nome(self):
        nome = self.cleaned_data.get('nome')
        return validar_nome(nome)

    
class CupomForm(forms.ModelForm):
    class Meta:
        model = Cupom
        fields = ['loja','codigo', 'descricao', 'data_validade', 'desconto', 'ativo']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['loja'].widget.attrs['class'] = 'cupom-input'
        self.fields['codigo'].widget.attrs['placeholder'] = 'CODIGO'
        self.fields['descricao'].widget.attrs['placeholder'] = 'Ex: O cupom depende da condição ... para ser utilizado.'
        self.fields['data_validade'].widget.attrs['placeholder'] = 'xx/xx/xxxx'
        self.fields['desconto'].widget.attrs['class'] = 'cupom-input'
        self.fields['desconto'].widget.attrs['placeholder'] = 'Ex.: 10.00'
        self.fields['ativo'].widget.attrs['class'] = 'form-check-input'

    def clean_codigo(self):
        codigo = self.cleaned_data.get('codigo')

        if len(codigo.strip()) < 5:
            raise forms.ValidationError(
                'O código do cupom deve conter pelo menos 5 caracteres!'
            )
        if not any(letra.isalpha() for letra in codigo):
            raise forms.ValidationError(
                'O código do cupom deve conter pelo menos uma letra!'
            )

        return codigo


class BannerForm(forms.ModelForm):
    class Meta:
        model = Banner
        fields = [
            'etiqueta',
            'titulo',
            'imagem',
            'descricao',
            'link',
            'texto_botao',
            'ordem',
            'ativo',
        ]

        widgets = {
            'etiqueta': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: OFERTA RELÂMPAGO'
            }),

            'titulo': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Digite o título do banner'
            }),

            'descricao': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Digite uma descrição',
                'rows': 3
            }),

            'link': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://exemplo.com'
            }),

            'texto_botao': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: Saiba mais'
            }),

            'ordem': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 0
            }),

            'imagem': forms.FileInput(attrs={
                'class': 'form-control', 'accept': 'image/*'
            }),

            'ativo': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
        }

    def clean_titulo(self):
        titulo = self.cleaned_data.get('titulo')

        if len(titulo.strip()) < 5:
            raise forms.ValidationError(
                'O título do banner deve conter ao menos 5 caracteres!'
            )

        if not any(letra.isalpha() for letra in titulo):
            raise forms.ValidationError(
                'O título do banner deve conter letras!'
            )

        return titulo

    def clean_etiqueta(self):
        etiqueta = self.cleaned_data.get('etiqueta')

        if len(etiqueta.strip()) < 5:
            raise forms.ValidationError(
                'A etiqueta banner deve conter ao menos 5 caracteres!'
            )

        if not any(letra.isalpha() for letra in etiqueta):
            raise forms.ValidationError(
                'A etiqueta do banner deve conter letras!'
            )

        return etiqueta