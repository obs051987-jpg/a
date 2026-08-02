"""
Flashcards Offline - App Android (Kivy)

Estrutura esperada de pastas (ex: sincronizada do Google Drive para o celular):

Flashcards/
├── Biologia/
│   ├── Bactérias - tipos de reprodução.csv
│   ├── Bactérias - parede celular.csv
├── História/
│   ├── Revolução Francesa - causas.csv

Cada .csv tem UMA linha: pergunta,resposta (sem cabeçalho).

Sistema de repetição: Leitner simplificado (inspirado em SM-2), 100% offline.
- Cada matéria tem um arquivo oculto ".revisao.json" na mesma pasta, guardando
  o "nível" (box) e a "data de próxima revisão" de cada card.
- Fácil  -> sobe de nível (intervalo cresce: 1, 3, 7, 15, 30, 60 dias...)
- Médio  -> mantém o nível, revisa de novo no mesmo intervalo
- Difícil -> volta pro nível 0 (revisa amanhã)
"""

import os
import csv
import json
import random
from datetime import date, timedelta

from kivy.app import App
from kivy.uix.screenmanager import ScreenManager, Screen, SlideTransition
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.properties import StringProperty, ListProperty, DictProperty, NumericProperty
from kivy.storage.jsonstore import JsonStore

STATE_FILENAME = ".revisao.json"
BOX_INTERVALS_DIAS = [0, 1, 3, 7, 15, 30, 60, 120]  # índice = nível (box)

CONFIG_STORE_PATH = os.path.join(os.path.expanduser("~"), ".flashcards_config.json")


def hoje_str():
    return date.today().isoformat()


def carregar_estado(pasta_materia):
    caminho = os.path.join(pasta_materia, STATE_FILENAME)
    if os.path.exists(caminho):
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def salvar_estado(pasta_materia, estado):
    caminho = os.path.join(pasta_materia, STATE_FILENAME)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False, indent=2)


def ler_card_csv(caminho_arquivo):
    """Lê um .csv de 1 linha pergunta,resposta. Tolerante a vírgulas na resposta."""
    with open(caminho_arquivo, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        linhas = [linha for linha in reader if linha]
    if not linhas:
        return None
    linha = linhas[0]
    if len(linha) < 2:
        return None
    pergunta = linha[0].strip()
    resposta = ",".join(linha[1:]).strip()
    return pergunta, resposta


class RootConfig:
    """Guarda a última pasta raiz de Flashcards escolhida pelo usuário."""

    @staticmethod
    def carregar():
        if os.path.exists(CONFIG_STORE_PATH):
            try:
                with open(CONFIG_STORE_PATH, "r", encoding="utf-8") as f:
                    return json.load(f).get("pasta_raiz", "")
            except Exception:
                return ""
        return ""

    @staticmethod
    def salvar(pasta_raiz):
        with open(CONFIG_STORE_PATH, "w", encoding="utf-8") as f:
            json.dump({"pasta_raiz": pasta_raiz}, f)


# ---------------------------------------------------------------------------
# TELA 1: Escolher a pasta raiz "Flashcards"
# ---------------------------------------------------------------------------
class TelaEscolherPasta(Screen):
    def on_pre_enter(self):
        self.ids.file_chooser.path = os.path.expanduser("~")

    def escolher(self):
        sel = self.ids.file_chooser.selection
        caminho = sel[0] if sel else self.ids.file_chooser.path
        if os.path.isdir(caminho):
            RootConfig.salvar(caminho)
            self.manager.get_screen("materias").pasta_raiz = caminho
            self.manager.current = "materias"


# ---------------------------------------------------------------------------
# TELA 2: Lista de matérias (subpastas) dentro da pasta raiz
# ---------------------------------------------------------------------------
class TelaMaterias(Screen):
    pasta_raiz = StringProperty("")

    def on_pre_enter(self):
        self.montar_lista()

    def montar_lista(self):
        grid = self.ids.grid_materias
        grid.clear_widgets()
        if not self.pasta_raiz or not os.path.isdir(self.pasta_raiz):
            grid.add_widget(Label(text="Nenhuma pasta selecionada.", size_hint_y=None, height=48))
            return

        subpastas = sorted([
            d for d in os.listdir(self.pasta_raiz)
            if os.path.isdir(os.path.join(self.pasta_raiz, d)) and not d.startswith(".")
        ])

        if not subpastas:
            grid.add_widget(Label(text="Nenhuma matéria (subpasta) encontrada aqui.", size_hint_y=None, height=48))
            return

        for materia in subpastas:
            caminho_materia = os.path.join(self.pasta_raiz, materia)
            total, pendentes = self.contar_cards(caminho_materia)
            texto = f"{materia}   ({pendentes} para revisar / {total} total)"
            btn = Button(text=texto, size_hint_y=None, height=56)
            btn.bind(on_release=lambda inst, m=caminho_materia, nome=materia: self.abrir_materia(m, nome))
            grid.add_widget(btn)

    def contar_cards(self, caminho_materia):
        arquivos = [f for f in os.listdir(caminho_materia) if f.lower().endswith(".csv")]
        estado = carregar_estado(caminho_materia)
        hoje = hoje_str()
        pendentes = 0
        for arq in arquivos:
            info = estado.get(arq, {"box": 0, "due": hoje})
            if info.get("due", hoje) <= hoje:
                pendentes += 1
        return len(arquivos), pendentes

    def abrir_materia(self, caminho_materia, nome_materia):
        tela_estudo = self.manager.get_screen("estudo")
        tela_estudo.iniciar(caminho_materia, nome_materia)
        self.manager.current = "estudo"

    def trocar_pasta_raiz(self):
        self.manager.current = "escolher_pasta"


# ---------------------------------------------------------------------------
# TELA 3: Sessão de estudo (mostra pergunta -> resposta -> avaliação)
# ---------------------------------------------------------------------------
class TelaEstudo(Screen):
    pergunta_atual = StringProperty("")
    resposta_atual = StringProperty("")
    mostrando_resposta = False
    progresso_texto = StringProperty("")
    nome_materia = StringProperty("")

    def iniciar(self, caminho_materia, nome_materia):
        self.caminho_materia = caminho_materia
        self.nome_materia = nome_materia
        self.estado = carregar_estado(caminho_materia)
        self.fila = self._montar_fila_do_dia()
        self.total_sessao = len(self.fila)
        self.revisados_sessao = 0
        self.proximo_card()

    def _montar_fila_do_dia(self):
        hoje = hoje_str()
        arquivos = [f for f in os.listdir(self.caminho_materia) if f.lower().endswith(".csv")]
        pendentes = []
        for arq in arquivos:
            info = self.estado.get(arq, {"box": 0, "due": hoje})
            if info.get("due", hoje) <= hoje:
                pendentes.append(arq)
        random.shuffle(pendentes)
        return pendentes

    def proximo_card(self):
        self.mostrando_resposta = False
        self.ids.botoes_avaliacao.opacity = 0
        self.ids.botoes_avaliacao.disabled = True
        self.ids.btn_revelar.disabled = False

        if not self.fila:
            self.pergunta_atual = "🎉 Tudo revisado por hoje nessa matéria!"
            self.resposta_atual = ""
            self.progresso_texto = f"{self.revisados_sessao}/{self.total_sessao} concluídos"
            self.ids.btn_revelar.disabled = True
            return

        self.arquivo_atual = self.fila[0]
        caminho_arquivo = os.path.join(self.caminho_materia, self.arquivo_atual)
        card = ler_card_csv(caminho_arquivo)
        if card is None:
            # arquivo malformado, pula
            self.fila.pop(0)
            self.proximo_card()
            return
        self.pergunta_atual, self.resposta_atual = card
        restantes = len(self.fila)
        self.progresso_texto = f"{self.revisados_sessao} concluídos · {restantes} na fila"

    def revelar_resposta(self):
        self.mostrando_resposta = True
        self.ids.botoes_avaliacao.opacity = 1
        self.ids.botoes_avaliacao.disabled = False
        self.ids.btn_revelar.disabled = True

    def avaliar(self, nivel_resposta):
        """nivel_resposta: 'dificil', 'medio' ou 'facil'"""
        arq = self.arquivo_atual
        info = self.estado.get(arq, {"box": 0, "due": hoje_str()})
        box_atual = info.get("box", 0)
        max_box = len(BOX_INTERVALS_DIAS) - 1

        if nivel_resposta == "dificil":
            novo_box = 0
        elif nivel_resposta == "medio":
            novo_box = box_atual  # mantém o nível, mas ainda assim avança a data
            novo_box = max(1, novo_box)
        else:  # facil
            novo_box = min(box_atual + 1, max_box)

        dias = BOX_INTERVALS_DIAS[novo_box] if novo_box > 0 else 1
        nova_data = (date.today() + timedelta(days=dias)).isoformat()

        self.estado[arq] = {"box": novo_box, "due": nova_data}
        salvar_estado(self.caminho_materia, self.estado)

        self.fila.pop(0)
        self.revisados_sessao += 1
        self.proximo_card()

    def voltar(self):
        self.manager.current = "materias"


class FlashcardsApp(App):
    def build(self):
        sm = ScreenManager(transition=SlideTransition())
        sm.add_widget(TelaEscolherPasta(name="escolher_pasta"))
        sm.add_widget(TelaMaterias(name="materias"))
        sm.add_widget(TelaEstudo(name="estudo"))

        pasta_salva = RootConfig.carregar()
        if pasta_salva and os.path.isdir(pasta_salva):
            sm.get_screen("materias").pasta_raiz = pasta_salva
            sm.current = "materias"
        else:
            sm.current = "escolher_pasta"
        return sm


if __name__ == "__main__":
    FlashcardsApp().run()
