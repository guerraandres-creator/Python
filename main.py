import math

from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.utils import get_color_from_hex as hexa

FUENTE = "DejaVuSans"  # incluida en Kivy; tiene π √ ← ÷ × ʸ

# texto y fondo de cada tipo de tecla
ESTILOS = {
    "num": ("#F4F6F9", "#3A404A"),
    "op": ("#9AD1FF", "#2B303A"),
    "sci": ("#E2E8F0", "#242932"),
    "enter": ("#FFFFFF", "#D97706"),
    "clear": ("#FEE2E2", "#7F1D1D"),
}


def pintar_fondo(widget, color):
    with widget.canvas.before:
        Color(*hexa(color))
        fondo = Rectangle(pos=widget.pos, size=widget.size)
    widget.bind(pos=lambda w, v: setattr(fondo, "pos", v),
                size=lambda w, v: setattr(fondo, "size", v))


def crear_texto(texto, color, tamano, alinear="right", recortar="left"):
    lbl = Label(text=texto, color=hexa(color), font_size=sp(tamano),
                font_name=FUENTE, halign=alinear, valign="middle",
                shorten=True, shorten_from=recortar)
    lbl.bind(size=lambda w, v: setattr(w, "text_size", v))
    return lbl


class Calculadora(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=dp(10),
                         spacing=dp(8), **kwargs)
        self.expresion = ""
        self.deg_mode = True
        self.ultimo_resultado = ""
        pintar_fondo(self, "#1E2229")

        # Pantalla tipo LCD
        pantalla = BoxLayout(orientation="vertical", size_hint_y=0.24,
                             padding=(dp(12), dp(8)))
        pintar_fondo(pantalla, "#C8D3C5")
        estado = BoxLayout(size_hint_y=0.25)
        self.lbl_modo = crear_texto("DEG", "#2B332A", 14, "left")
        self.lbl_ans = crear_texto("ANS: 0", "#3D493C", 14, "right", "right")
        estado.add_widget(self.lbl_modo)
        estado.add_widget(self.lbl_ans)
        self.lbl_expresion = crear_texto("", "#3D493C", 16)
        self.lbl_expresion.size_hint_y = 0.3
        self.lbl_pantalla = crear_texto("0", "#141A14", 36)
        self.lbl_pantalla.size_hint_y = 0.45
        for w in (estado, self.lbl_expresion, self.lbl_pantalla):
            pantalla.add_widget(w)
        self.add_widget(pantalla)

        # Fila de utilidades
        arriba = GridLayout(cols=4, spacing=dp(4), size_hint_y=0.1)
        for texto, accion, estilo in (
            ("DEG/RAD", self.alternar_angulo, "sci"),
            ("ANS", lambda: self.agregar("ANS"), "sci"),
            ("←", self.borrar_uno, "clear"),
            ("CLR", self.limpiar_todo, "clear"),
        ):
            arriba.add_widget(self.boton(texto, accion, estilo))
        self.add_widget(arriba)

        teclado = GridLayout(cols=5, spacing=dp(4), size_hint_y=0.66)
        teclas = [
            ("sin", "sin(", "sci"), ("cos", "cos(", "sci"), ("tan", "tan(", "sci"), ("(", "(", "op"), (")", ")", "op"),
            ("ln", "ln(", "sci"), ("log", "log10(", "sci"), ("√x", "sqrt(", "sci"), ("x²", "**2", "sci"), ("xʸ", "**", "op"),
            ("π", "pi", "sci"), ("7", "7", "num"), ("8", "8", "num"), ("9", "9", "num"), ("÷", "/", "op"),
            ("e", "e", "sci"), ("4", "4", "num"), ("5", "5", "num"), ("6", "6", "num"), ("×", "*", "op"),
            ("1/x", "1/(", "sci"), ("1", "1", "num"), ("2", "2", "num"), ("3", "3", "num"), ("−", "-", "op"),
            ("+/−", "NEG", "op"), ("0", "0", "num"), (".", ".", "num"), ("+", "+", "op"), ("ENTER", "EVAL", "enter"),
        ]
        for texto, token, estilo in teclas:
            if token == "EVAL":
                accion = self.calcular
            elif token == "NEG":
                accion = self.cambiar_signo
            else:
                accion = lambda t=token: self.agregar(t)
            teclado.add_widget(self.boton(texto, accion, estilo))
        self.add_widget(teclado)

    def boton(self, texto, accion, estilo):
        color_texto, color_fondo = ESTILOS[estilo]
        b = Button(text=texto, font_name=FUENTE, font_size=sp(18), bold=True,
                   color=hexa(color_texto), background_normal="",
                   background_color=hexa(color_fondo))
        b.bind(on_release=lambda _b: accion())
        return b

    def alternar_angulo(self):
        self.deg_mode = not self.deg_mode
        self.lbl_modo.text = "DEG" if self.deg_mode else "RAD"

    def limpiar_todo(self):
        self.expresion = ""
        self.actualizar_pantalla()

    def borrar_uno(self):
        self.expresion = self.expresion[:-1]
        self.actualizar_pantalla()

    def cambiar_signo(self):
        if not self.expresion:
            self.expresion = "-"
        elif self.expresion.startswith("-"):
            self.expresion = self.expresion[1:]
        else:
            self.expresion = f"-({self.expresion})"
        self.actualizar_pantalla()

    def agregar(self, token):
        self.expresion += token
        self.actualizar_pantalla()

    def actualizar_pantalla(self):
        self.lbl_expresion.text = self.expresion
        self.lbl_pantalla.text = self.expresion or "0"

    def _trig(self, fn, x):
        return fn(math.radians(x) if self.deg_mode else x)

    def calcular(self):
        if not self.expresion.strip():
            return
        contexto = {
            "__builtins__": {},
            "pi": math.pi,
            "e": math.e,
            "ANS": float(self.ultimo_resultado or 0),
            "sin": lambda x: self._trig(math.sin, x),
            "cos": lambda x: self._trig(math.cos, x),
            "tan": lambda x: self._trig(math.tan, x),
            "ln": math.log,
            "log10": math.log10,
            "sqrt": math.sqrt,
        }
        try:
            resultado = eval(self.expresion, contexto)
            if isinstance(resultado, float) and abs(resultado) < 1e-12:
                resultado = 0.0
            texto = f"{resultado:.10g}" if isinstance(resultado, float) else str(resultado)
            self.lbl_expresion.text = self.expresion
            self.lbl_pantalla.text = texto
            self.lbl_ans.text = f"ANS: {texto}"
            self.ultimo_resultado = self.expresion = texto
        except ZeroDivisionError:
            self.lbl_pantalla.text = "Err: Div/0"
            self.expresion = ""
        except Exception:
            self.lbl_pantalla.text = "Error"
            self.expresion = ""


class CalculadoraApp(App):
    title = "Calculadora Científica HP"

    def build(self):
        Window.clearcolor = hexa("#1E2229")
        return Calculadora()


if __name__ == "__main__":
    CalculadoraApp().run()
