import tkinter as tk
from tkinter import Menu

def no_action():
    """Función de marcador de posición para los comandos del menú."""
    pass

def create_game_window():
    """Crea la ventana principal del juego con un menú."""
    root = tk.Tk()
    root.title("Juego Gráfico")

    # Obtener las dimensiones de la pantalla para el modo de pantalla completa
    screen_width = root.winfo_screenwidth()
    screen_height = root.winfo_screenheight()
    root.geometry(f"{screen_width}x{screen_height}+0+0")
    
    # Crear la barra de menú
    menubar = Menu(root)
    root.config(menu=menubar)

    # Menú "Juego"
    game_menu = Menu(menubar, tearoff=0)
    menubar.add_cascade(label="Juego", menu=game_menu)
    game_menu.add_command(label="Cargar Partida", command=no_action)
    game_menu.add_command(label="Puntuaciones", command=no_action)
    game_menu.add_separator()
    game_menu.add_command(label="Salir", command=root.quit)

    # Menú "Jugador"
    player_menu = Menu(menubar, tearoff=0)
    menubar.add_cascade(label="Jugador", menu=player_menu)
    player_menu.add_command(label="Cambiar Nombre", command=no_action)

    # Un 'placeholder' de texto para indicar que la ventana está lista
    tk.Label(root, text="Pantalla de juego", font=("Helvetica", 24)).pack(expand=True)
    
    root.mainloop()

if __name__ == "__main__":
    create_game_window()