# ~gg

[Site em português](https://gabrivoy.github.io/pt/) · [English site](https://gabrivoy.github.io/) · [Read this guide in English](README.md)

Sou Gabriel Ribeiro Gomes, **gg** para os amigos e [gabrivoy](https://github.com/gabrivoy) na internet. No meu terminal, `~` representa meu diretório pessoal. Aqui é minha casa na internet.

Queria um lugar onde uma nota técnica e uma reflexão sobre um livro pudessem ficar lado a lado. Escrevo em português e em inglês. Cada texto pode ter seu próprio idioma, fotos e outros arquivos, tudo na mesma pasta.

[![Página inicial em português no tema claro, com a marca ~gg, o retrato e a biografia](docs/home-pt.png)](https://gabrivoy.github.io/pt/)

[Rodar localmente](#rodar-localmente) · [Editar o site](#editar-o-site) · [Escrever um texto](#escrever-um-texto) · [Traduzir](#traduzir) · [Publicar](#publicar)

Abra o [guia de identidade visual](docs/identity/index.html) no navegador a partir da sua cópia local do repositório. Ele reúne os dois temas, os logotipos, a tipografia e as cores dos gráficos. A pasta `docs/identity/` funciona offline e fica fora do site gerado pelo Hugo.

## Rodar localmente

O [Hugo](https://gohugo.io/) lê o Markdown de `content/`, combina os textos com os templates de `layouts/` e gera um site estático em `public/`. Para gerar o site, basta instalar o Hugo. O GitHub Pages usa a versão **0.173.2** neste projeto.

Na raiz do projeto, rode os dois comandos abaixo.

```sh
hugo version
hugo server -D
```

Abra a página em [português](http://localhost:1313/pt/) ou [inglês](http://localhost:1313/). Deixe o terminal aberto, edite um arquivo Markdown e salve. O navegador recarrega a página automaticamente.

| Tarefa | Comando |
| --- | --- |
| Visualizar rascunhos | `hugo server -D` |
| Ver apenas o conteúdo publicado | `hugo server` |
| Parar o servidor | `Ctrl+C` |
| Gerar o site estático | `hugo --minify` |

## Editar o site

| O que editar | Português | Inglês |
| --- | --- | --- |
| Apresentação, biografia e links dos perfis | [Início](content/pt/_index.md) | [Home](content/en/_index.md) |
| Textos técnicos | [Técnico](content/pt/technical/) | [Technical](content/en/technical/) |
| Reflexões, resenhas e fotos | [Pessoal](content/pt/personal/) | [Personal](content/en/personal/) |
| Projetos | [Projetos](content/pt/projects/) | [Projects](content/en/projects/) |
| CV no navegador | [CV](content/pt/cv.md) | [CV](content/en/cv.md) |
| Textos da interface | [pt.toml](i18n/pt.toml) | [en.toml](i18n/en.toml) |

**Página inicial.** O bloco YAML entre as duas primeiras linhas com `---` se chama *front matter*. Edite `subtitle`, `nickname` e `lead` para mudar a apresentação ao lado da foto. A biografia começa depois do segundo `---` e termina com os interesses pessoais. Escreva **Brasil** com S nos dois idiomas.

**CV.** O currículo público fica em Markdown. Cada versão tem um link para pedir o PDF por e-mail. Guarde os PDFs completos, os fontes LaTeX e as ferramentas de compilação em `cv/` na raiz do projeto. O Git ignora essa pasta, então faça um backup separado. Mantenha os arquivos privados fora de `static/`, pois o Hugo copia todo o conteúdo dessa pasta para o site.

## Escrever um texto

Crie uma branch por artigo a partir da `main`. Use `technical-AAAAMMDD-slug` ou `personal-AAAAMMDD-slug` com a data de início da escrita em São Paulo. Use o mesmo slug em minúsculas e com hífens na pasta do artigo. A data de publicação pode mudar sem afetar a URL.

```sh
git switch main
git switch -c technical-20261229-meu-texto
```

Mantenha `index.md`, a pasta opcional `figures/` e os exemplos para download juntos em `content/pt/technical/meu-texto/` ou no idioma e seção correspondentes. Todo arquivo dessa pasta pode ser publicado. Guarde notas privadas em `_notes/`, que o Git ignora. Mesmo rascunhos ficam visíveis em uma branch pública.

1. **Crie um rascunho.** Escolha um dos comandos e substitua `meu-texto` por um nome curto para a URL. O primeiro comando cria uma página em `/pt/technical/meu-texto/`.

   ```sh
   hugo new content content/pt/technical/meu-texto/index.md
   hugo new content content/pt/personal/meu-texto/index.md
   hugo new content content/en/projects/meu-projeto/index.md
   ```

2. **Edite o novo `index.md`.** O Hugo preenche o título e a data a partir do [modelo padrão](archetypes/default.md). Use `index.md` para cada texto e `_index.md` para a página inicial ou a abertura de uma seção.

   ```markdown
   ---
   title: "Título do texto"
   date: 2026-01-15
   description: "Um resumo curto para os leitores e os buscadores."
   tags: [Python, AI]
   draft: true
   ---

   Comece com um parágrafo.

   ## Uma seção

   Use **negrito**, *itálico* e [links](https://gohugo.io/).
   ```

   Use a data real de publicação. Se fizer uma revisão, acrescente `lastmod` com uma data posterior. Para publicar sem tags, use `tags: []`.

3. **Inclua fotos e outros arquivos.** O Hugo chama a pasta que contém o `index.md` de *page bundle*. Coloque os arquivos ao lado do Markdown e use caminhos relativos. Para incluir uma capa, adicione `cover: capa.jpg` e a descrição da imagem em `coverAlt` no front matter.

   ```markdown
   ![Descrição da fotografia](foto.jpg)

   [Baixar anexo](anexo.pdf)
   ```

4. **Confira a prévia e teste os links.** As seções Técnico e Pessoal mostram os textos mais recentes primeiro. Cada uma tem seu próprio feed RSS em `index.xml`. Projetos entra no menu assim que o primeiro projeto naquele idioma é publicado.

### Tags

Uma tag nova aparece assim que um texto com ela é publicado. Use os mesmos nomes e a mesma grafia nos dois idiomas. O Hugo gera as páginas de tags automaticamente. Os filtros consideram apenas a seção e o idioma atuais, mesmo quando uma tag é compartilhada por duas seções. **Todos** volta à lista completa.

## Traduzir

Crie a mesma pasta no outro idioma. O Hugo reconhece automaticamente estes arquivos como traduções.

```text
content/pt/technical/meu-texto/index.md
content/en/technical/meu-texto/index.md
```

Traduza o título, o resumo, o corpo do texto e as descrições das imagens. Para usar URLs diferentes, defina o mesmo `translationKey` nos dois arquivos. A tradução é opcional. Se o texto existir em apenas um idioma, a outra bandeira abre a seção correspondente.

## Publicar

1. Mude para `draft: false`. Textos com data futura entram no site na primeira compilação após o horário de publicação. O projeto usa o fuso de São Paulo.
2. Pare o servidor local e gere uma versão de produção.

   ```sh
   hugo --minify --cleanDestinationDir --panicOnWarning --printI18nWarnings --printPathWarnings
   ```

3. Revise as alterações. Selecione para o commit apenas a pasta do texto e seus arquivos.

   ```sh
   git status --short
   git add content/pt/technical/meu-texto/
   git diff --cached
   git commit -m "feat(technical): publish meu-texto"
   ```

4. Na primeira configuração, selecione **Settings → Pages → Build and deployment → Source → GitHub Actions** no repositório do GitHub. Quando quiser publicar, `git push origin main` aciona o [fluxo do Pages](.github/workflows/pages.yml). Também é possível iniciá-lo manualmente. Confira a execução na aba Actions e abra as duas versões do site.

O Pages publica apenas o conteúdo de `public/`. O Git ignora essa pasta, o cache, o arquivo de bloqueio do Hugo e as referências locais em `_resources/`. Em um repositório público, qualquer pessoa pode ler os arquivos versionados.

## Sobre o design

A página inicial é uma apresentação curta. A organização dos textos tem como inspiração o site de [Steph Ango](https://stephango.com/). Os [templates](layouts/) e o [CSS](static/style.css) usam as fontes locais Space Grotesk e DM Sans, a [marca ~gg](static/images/gg.svg) e uma paleta em tons de creme e verde. O Hugo gera uma versão menor do [retrato](assets/portrait.png) sem mudar o enquadramento.

O tema escuro é o padrão. O único [JavaScript](static/theme.js) do site alterna o tema e guarda a preferência do leitor. A navegação, a troca de idioma, os filtros de tags e o RSS funcionam sem ele.
