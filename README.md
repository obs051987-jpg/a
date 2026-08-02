# Flashcards Offline

App de flashcards 100% offline pra celular, feito em Python (Kivy).

## O que ele faz

- Você aponta ele pra uma pasta `Flashcards/` (a mesma estrutura que o Claude já usa
  pra salvar os cards no seu Drive: uma subpasta por matéria, um `.csv` por card).
- Ele mostra as matérias com quantos cards estão pendentes pra hoje.
- Na sessão de estudo: mostra a pergunta, você toca em "Mostrar resposta", e avalia
  Difícil / Médio / Fácil.
- Cada avaliação empurra o card pra frente na fila de revisão (sistema tipo Leitner,
  parecido com SM-2): Difícil volta pro início, Médio mantém o intervalo, Fácil
  aumenta o intervalo (1 → 3 → 7 → 15 → 30 → 60 → 120 dias).
- Tudo salvo localmente num arquivo oculto `.revisao.json` dentro de cada pasta de
  matéria — nada de internet, nada de conta. Continua funcionando mesmo sem sincronizar
  o Drive.

## Como usar no celular (passo a passo)

Como não dá pra compilar o `.apk` direto aqui, o caminho mais simples é:

### 1. Suba essa pasta pro GitHub
1. Crie um repositório novo (pode ser privado) no GitHub.
2. Suba todos os arquivos desse projeto (`main.py`, `flashcards.kv`, `buildozer.spec`,
   `.github/workflows/build.yml`) pra esse repositório.

### 2. Deixe o GitHub compilar o APK pra você
1. Na aba **Actions** do repositório, o workflow "Build APK" já vai rodar sozinho
   (ou clique em "Run workflow" se quiser forçar).
2. Espera uns 15-20 minutos (a primeira vez demora mais, baixando o Android SDK/NDK).
3. Quando terminar, entra no "Job" concluído e baixa o artefato `flashcards-apk` —
   é um `.zip` com o `.apk` dentro.

### 3. Instala no celular
1. Copia o `.apk` pro celular (Drive, cabo USB, o que for).
2. Abre o arquivo no celular e permite "instalar de fontes desconhecidas" se pedir.
3. Na primeira vez que abrir o app, ele vai pedir permissão de armazenamento —
   aceita, é pra ele conseguir ler a pasta `Flashcards/`.
4. Selecione a pasta `Flashcards` (a que sincroniza com seu Drive/Second Brain) e
   pronto, já começa a estudar.

## Rodar no PC antes de gerar o APK (opcional, pra testar)

```bash
pip install kivy
python main.py
```

Só aponta pra uma pasta de teste com a mesma estrutura (subpasta = matéria,
`.csv` = pergunta,resposta) e testa o fluxo.

## Sobre os intervalos (ajustável)

Estão na constante `BOX_INTERVALS_DIAS` em `main.py`:
`[0, 1, 3, 7, 15, 30, 60, 120]` dias. Se quiser mudar (por exemplo, Fácil pular
direto pra 5 dias em vez de 3), é só editar essa lista.
