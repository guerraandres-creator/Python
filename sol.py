import math
import turtle

# Configuración de la ventana
pantalla = turtle.Screen()
pantalla.bgcolor("#1E293B")  # Fondo oscuro para resaltar el sol
pantalla.title("Sol en Python")

# Configuración de la tortuga
sol = turtle.Turtle()
sol.speed(0)
sol.pensize(2)

# Dibujar el círculo central del sol
radio = 80
sol.penup()
sol.goto(0, -radio)
sol.pendown()
sol.color("#F59E0B", "#FBBF24")  # Borde naranja, relleno amarillo
sol.begin_fill()
sol.circle(radio)
sol.end_fill()

# Dibujar los rayos alrededor del sol
num_rayos = 16
longitud_rayo = 45
distancia_inicio = radio + 15

sol.color("#FBBF24")
sol.pensize(4)

for i in range(num_rayos):
  angulo = math.radians(i * (360 / num_rayos))

  # Punto de inicio del rayo
  x_inicio = distancia_inicio * math.cos(angulo)
  y_inicio = distancia_inicio * math.sin(angulo)

  # Punto final del rayo
  x_fin = (distancia_inicio + longitud_rayo) * math.cos(angulo)
  y_fin = (distancia_inicio + longitud_rayo) * math.sin(angulo)

  sol.penup()
  sol.goto(x_inicio, y_inicio)
  sol.pendown()
  sol.goto(x_fin, y_fin)

# Ocultar la tortuga y mantener la ventana abierta
sol.hideturtle()
pantalla.mainloop()