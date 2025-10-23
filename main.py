import tkinter as tk
from tkinter import messagebox
import psycopg2
from psycopg2 import extras # Útil para cargar diccionarios (opcional, pero buena práctica)
from PIL import Image, ImageTk

# --- objetos globales para que tkinter no los elimine ---
alive_photo = None
dead_photo = None
GRID_SIZE = 30


# Variables para control de animación
is_running = False
animation_delay = 200 # Milisegundos entre generaciones (5 veces por segundo)



# --- 1. CONFIGURACIÓN DE LA BASE DE DATOS ---

DB_NAME = "jgdelavida"
DB_USER = "postgres"
DB_PASS = "1234"
DB_HOST = "localhost"

# --- 2. CONFIGURACIÓN DE LA CUADRÍCULA (GRID) Y JUEGO ---

GRID_SIZE = 30 # Tamaño de la cuadrícula: 30x30
CELL_SIZE = 20 # Tamaño en píxeles de cada celda para Tkinter
INITIAL_GENERATION = 0

# Estructura de datos en memoria: Diccionario de celdas vivas (x, y)
# Ejemplo: {(5, 5): 1, (6, 5): 1, (7, 5): 1}
grid_data = {} 
current_generation = INITIAL_GENERATION
current_user_id = 1 # ID de usuario por defecto para pruebas
current_game_id = None # El ID de la partida que se está jugando/guardando

# --- 3. CONEXIÓN Y UTILIDADES DE LA BASE DE DATOS ---

def get_db_connection():
    """Establece y devuelve la conexión a la base de datos."""
    try:
        conn = psycopg2.connect(
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS,
            host=DB_HOST
        )
        return conn
    except psycopg2.Error as e:
        messagebox.showerror("Error de BD", f"No se pudo conectar a la base de datos: {e}")
        return None

def fetch_available_games():
    """Obtiene una lista de partidas guardadas para el menú 'Cargar partida'."""
    conn = get_db_connection()
    if not conn:
        return []
        
    try:
        with conn.cursor(cursor_factory=extras.DictCursor) as cur:
            # Obtener solo las partidas del usuario actual
            cur.execute("""
                SELECT id_juego, nombre_partida, fecha_guardado 
                FROM juegos 
                WHERE id_usuario = %s
                ORDER BY fecha_guardado DESC
            """, (current_user_id,))
            games = cur.fetchall()
            return games
    except psycopg2.Error as e:
        messagebox.showerror("Error de Carga", f"Error al obtener las partidas: {e}")
        return []
    finally:
        if conn:
            conn.close()

#Funcion backend principal
def get_neighbors_count(x, y):
    """Calcula el número de vecinas vivas de una celda (x, y)."""
    live_neighbors = 0
    # Recorrer las 8 celdas circundantes
    for dx in [-1, 0, 1]:
        for dy in [-1, 0, 1]:
            # Ignorar la celda central (la celda misma)
            if dx == 0 and dy == 0:
                continue

            nx, ny = x + dx, y + dy

            # Implementar condiciones de frontera (Boundary Conditions):
            # 1. Borde Fijo (las celdas fuera del borde siempre están muertas)
            if 0 <= nx < GRID_SIZE and 0 <= ny < GRID_SIZE:
                # Comprobar si la vecina está viva en la estructura de datos
                if grid_data.get((nx, ny), 0) == 1:
                    live_neighbors += 1

            # NOTA: Para un 'universo infinito' (o toroidal), deberías
            # usar operaciones de módulo: nx = nx % GRID_SIZE, ny = ny % GRID_SIZE
            
    return live_neighbors

def calculate_next_generation():
    """Aplica las reglas del Juego de la Vida y calcula el estado siguiente."""
    global grid_data, current_generation
    
    # next_grid_data solo almacenará las celdas que estén vivas en la próxima generación
    next_grid_data = {}
    
    # Conjunto de celdas a considerar:
    # 1. Todas las celdas actualmente vivas.
    # 2. Todas las vecinas de las celdas actualmente vivas (candidatas a nacer).
    
    cells_to_check = set(grid_data.keys())
    
    # Añadir todas las vecinas de las celdas vivas al conjunto de verificación
    for x, y in grid_data.keys():
        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                nx, ny = x + dx, y + dy
                # Solo verificar dentro de los límites definidos
                if 0 <= nx < GRID_SIZE and 0 <= ny < GRID_SIZE:
                    cells_to_check.add((nx, ny))
    
    # Aplicar las reglas a cada celda candidata
    for x, y in cells_to_check:
        is_alive = grid_data.get((x, y), 0) == 1
        neighbors = get_neighbors_count(x, y)

        if is_alive:
            # Reglas 1, 2 y 3: Supervivencia de celda viva
            if neighbors == 2 or neighbors == 3:
                next_grid_data[(x, y)] = 1 # ¡Sobrevive!
        else:
            # Regla 4: Reproducción de celda muerta
            if neighbors == 3:
                next_grid_data[(x, y)] = 1 # ¡Nace!
    # 3. Actualizar el estado global y la generación
    grid_data = next_grid_data
    current_generation += 1
    
    # 4. Reflejar el cambio en la interfaz gráfica
    draw_grid()
    
    # 5. Marcar la partida como no guardada
    global current_game_id
    current_game_id = None

# --- 4. FUNCIONES DE PERSISTENCIA (GUARDAR/CARGAR) ---

def save_game(game_name):
    """Guarda el estado actual de la cuadrícula en la base de datos."""
    global current_game_id
    conn = get_db_connection()
    if not conn: return

    try:
        with conn.cursor() as cur:
            # 1. Crear una nueva entrada en la tabla 'juegos' (o actualizar la existente)
            if current_game_id is None:
                cur.execute("""
                    INSERT INTO juegos (id_usuario, nombre_partida) 
                    VALUES (%s, %s) 
                    RETURNING id_juego
                """, (current_user_id, game_name))
                current_game_id = cur.fetchone()[0]
                action = "Nueva partida guardada"
            else:
                # Si ya existe, actualiza el nombre y fecha, y borra las celdas antiguas
                cur.execute("UPDATE juegos SET nombre_partida = %s, fecha_guardado = NOW() WHERE id_juego = %s", (game_name, current_game_id))
                cur.execute("DELETE FROM celdas WHERE id_juego = %s AND generacion = %s", (current_game_id, current_generation))
                action = "Partida actualizada"

            # 2. Insertar las celdas vivas en la tabla 'celdas'
            cell_data = [
                (current_game_id, x, y, 1, current_generation) 
                for (x, y), state in grid_data.items() if state == 1
            ]

            if cell_data:
                # Insertar todas las celdas en un solo lote (más eficiente)
                extras.execute_values(
                    cur,
                    """
                        INSERT INTO celdas (id_juego, posicion_celda_x, posicion_celda_y, estado_celda, generacion) 
                        VALUES %s
                    """,
                    cell_data
                )
            
            conn.commit()
            messagebox.showinfo("Guardado Exitoso", f"{action} como '{game_name}' (ID: {current_game_id})")

    except psycopg2.Error as e:
        messagebox.showerror("Error al Guardar", f"Ocurrió un error al guardar la partida: {e}")
        conn.rollback()
    finally:
        if conn:
            conn.close()

def load_game(game_id):
    """Carga una partida específica de la base de datos."""
    global grid_data, current_game_id, current_generation
    conn = get_db_connection()
    if not conn: return
    
    try:
        with conn.cursor(cursor_factory=extras.DictCursor) as cur:
            # 1. Obtener los datos de las celdas
            cur.execute("""
                SELECT posicion_celda_x, posicion_celda_y, estado_celda, generacion
                FROM celdas 
                WHERE id_juego = %s
            """, (game_id,))
            cells = cur.fetchall()

            if not cells:
                messagebox.showwarning("Advertencia", "La partida seleccionada no tiene celdas.")
                return

            # 2. Reconstruir la cuadrícula en memoria
            grid_data = {}
            max_generation = 0
            for cell in cells:
                x = cell['posicion_celda_x']
                y = cell['posicion_celda_y']
                state = cell['estado_celda']
                gen = cell['generacion']
                
                # Para simplificar, solo cargamos el estado de la generación más alta guardada
                if gen >= max_generation:
                    if gen > max_generation:
                        grid_data = {} # Borrar datos de generaciones anteriores
                        max_generation = gen
                    
                    if state == 1:
                        grid_data[(x, y)] = 1
                    
            current_game_id = game_id
            current_generation = max_generation
            
            # 3. Actualizar la visualización de Tkinter
            draw_grid()
            messagebox.showinfo("Carga Exitosa", f"Partida ID {game_id} cargada. Generación: {current_generation}")

    except psycopg2.Error as e:
        messagebox.showerror("Error de Carga", f"Ocurrió un error al cargar la partida: {e}")
    finally:
        if conn:
            conn.close()

# --- 5. LÓGICA DE TKINTER (FRONTEND) ---

# Inicialización de la ventana principal
root = tk.Tk()
root.title("Conway's Game of Life")

# Canvas para dibujar la cuadrícula
canvas = tk.Canvas(root, width=GRID_SIZE * CELL_SIZE, height=GRID_SIZE * CELL_SIZE, bg='white')
canvas.pack(padx=10, pady=10)
next_button = tk.Button(root, text="Siguiente Generación", command=calculate_next_generation)
next_button.pack(pady=5)
# --- FUNCIÓN DE INICIALIZACIÓN DE IMÁGENES ---

def load_images():
    """Carga y redimensiona las imágenes para usarlas en el Canvas."""
    global alive_photo, dead_photo
    try:
        # 1. Cargar las imágenes (usando archivos PNG o cualquier formato)
        alive_img = Image.open("cell_alive.png")
        dead_img = Image.open("cell_dead.png")

        # 2. Redimensionar al tamaño de la celda (CELL_SIZE)
        alive_img = alive_img.resize((CELL_SIZE, CELL_SIZE), Image.Resampling.LANCZOS)
        dead_img = dead_img.resize((CELL_SIZE, CELL_SIZE), Image.Resampling.LANCZOS)

        # 3. Convertir a formato PhotoImage de Tkinter
        alive_photo = ImageTk.PhotoImage(alive_img)
        dead_photo = ImageTk.PhotoImage(dead_img)
        
    except FileNotFoundError:
        messagebox.showerror("Error de Imagen", "Asegúrate de que 'cell_alive.png' y 'cell_dead.png' estén en la misma carpeta.")
        root.quit()

def draw_grid():
    """Dibuja el estado actual de la cuadrícula en el canvas usando imágenes."""
    canvas.delete("all")
    
    # Dibujar la cuadrícula de fondo si es necesario
    # ... (código para dibujar el contorno, opcional) ...
    
    for r in range(GRID_SIZE):
        for c in range(GRID_SIZE):
            x_center = c * CELL_SIZE + CELL_SIZE // 2
            y_center = r * CELL_SIZE + CELL_SIZE // 2
            
            is_alive = grid_data.get((c, r), 0) == 1
            
            # 1. Seleccionar la imagen
            photo = alive_photo if is_alive else dead_photo
            
            # 2. Dibujar la imagen en el centro de la celda
            # Usamos create_image en lugar de create_rectangle
            canvas.create_image(
                x_center, 
                y_center, 
                image=photo, 
                tags=f"cell_{c}_{r}"
            )
            
    generation_label.config(text=f"Generación: {current_generation}")
    
def toggle_cell(event):
    """Maneja el clic del ratón para cambiar el estado de la celda."""
    c = event.x // CELL_SIZE
    r = event.y // CELL_SIZE
    
    if 0 <= c < GRID_SIZE and 0 <= r < GRID_SIZE:
        # Si la celda existe y está viva, la mata (la elimina del diccionario)
        if grid_data.get((c, r)) == 1:
            del grid_data[(c, r)]
        else:
            # Si está muerta o no existe, la hace viva
            grid_data[(c, r)] = 1
        
        draw_grid()
        global current_game_id
        current_game_id = None # La partida deja de ser una guardada hasta que se vuelva a guardar

canvas.bind("<Button-1>", toggle_cell) # Bind del clic izquierdo del ratón

# --- 6. INTERFAZ DE USUARIO (MENÚS Y BOTONES) ---

def show_save_dialog():
    """Muestra un diálogo para que el usuario ingrese el nombre de la partida."""
    dialog = tk.Toplevel(root)
    dialog.title("Guardar Partida")
    
    tk.Label(dialog, text="Nombre de la Partida:").pack(padx=10, pady=5)
    name_entry = tk.Entry(dialog, width=30)
    name_entry.pack(padx=10, pady=5)
    
    def on_save():
        name = name_entry.get().strip()
        if name:
            save_game(name)
            dialog.destroy()
        else:
            messagebox.showwarning("Advertencia", "Introduce un nombre para la partida.")
            
    tk.Button(dialog, text="Guardar", command=on_save).pack(pady=10)

def show_load_dialog():
    """Muestra un diálogo con la lista de partidas disponibles para cargar."""
    games = fetch_available_games()
    
    if not games:
        messagebox.showinfo("Cargar Partida", "No hay partidas guardadas para este usuario.")
        return

    dialog = tk.Toplevel(root)
    dialog.title("Cargar Partida")
    
    game_listbox = tk.Listbox(dialog, width=50, height=10)
    game_listbox.pack(padx=10, pady=10)
    
    game_map = {} # Mapeo de índice de lista a id_juego
    for i, game in enumerate(games):
        display_text = f"{game['nombre_partida']} (Guardado: {game['fecha_guardado'].strftime('%Y-%m-%d %H:%M')})"
        game_listbox.insert(tk.END, display_text)
        game_map[i] = game['id_juego']
        
    def on_load():
        try:
            selected_index = game_listbox.curselection()[0]
            game_id_to_load = game_map[selected_index]
            load_game(game_id_to_load)
            dialog.destroy()
        except IndexError:
            messagebox.showwarning("Advertencia", "Selecciona una partida.")

    tk.Button(dialog, text="Cargar", command=on_load).pack(pady=10)

def toggle_simulation():
    """Inicia o detiene la simulación automática."""
    global is_running
    is_running = not is_running
    
    if is_running:
        start_stop_button.config(text="Detener Simulación")
        run_generation_loop()
    else:
        start_stop_button.config(text="Iniciar Simulación")

def run_generation_loop():
    """Función recurrente para la animación."""
    if is_running:
        calculate_next_generation()
        # Programa esta función para que se ejecute de nuevo después del delay
        root.after(animation_delay, run_generation_loop)

def show_scores():
    """Simulación de la ventana de puntuaciones."""
    messagebox.showinfo("Puntuaciones", "La tabla de puntuaciones se implementará aquí. Por ahora, solo muestra la lista de partidas.")
    show_load_dialog() # Usamos la lista de juegos como ejemplo
    
def change_player_name():
    """Simulación del cambio de nombre del jugador (ejemplo, solo muestra el ID actual)."""
    messagebox.showinfo("Cambiar Nombre", f"Usuario actual: ID {current_user_id}. La lógica para cambiar el nombre o el ID se implementaría aquí.")

# Creación de la barra de menú (Menu Bar)
menubar = tk.Menu(root)
root.config(menu=menubar)

# Menú "Partida"
game_menu = tk.Menu(menubar, tearoff=0)
menubar.add_cascade(label="Partida", menu=game_menu)
game_menu.add_command(label="Cargar partida", command=show_load_dialog)
game_menu.add_command(label="Guardar partida", command=show_save_dialog)
game_menu.add_command(label="Puntuaciones", command=show_scores)
game_menu.add_separator()
game_menu.add_command(label="Salir", command=root.quit)




# Menú "Jugador"
player_menu = tk.Menu(menubar, tearoff=0)
menubar.add_cascade(label="Jugador", menu=player_menu)
player_menu.add_command(label="Cambiar nombre del jugador", command=change_player_name)
player_menu.add_command(label="Acerca de", command=None)
#<a target="_blank" href="https://icons8.com/icon/102228/lotus">Loto</a> icono de <a target="_blank" href="https://icons8.com">Icons8</a>

# Etiqueta para la Generación (debajo del canvas)
generation_label = tk.Label(root, text=f"Generación: {current_generation}")
generation_label.pack(pady=5)

# --- 7. INICIO DEL SCRIPT ---

# Inicializar la cuadrícula con algunas "plantas" (ej. un Glider inicial)
# Posiciones del Glider (ej. en el centro de la cuadrícula)
center = GRID_SIZE // 2
glider_pattern = [(center, center + 1), (center + 1, center + 2), (center + 2, center), (center + 2, center + 1), (center + 2, center + 2)]
for x, y in glider_pattern:
    grid_data[(x, y)] = 1
def toggle_simulation():
    """Inicia o detiene la simulación automática."""
    global is_running
    is_running = not is_running
    
    if is_running:
        start_stop_button.config(text="Detener Simulación")
        run_generation_loop()
    else:
        start_stop_button.config(text="Iniciar Simulación")

start_stop_button = tk.Button(root, text="Iniciar Simulación", command=toggle_simulation)
start_stop_button.pack(pady=5)

def run_generation_loop():
    """Función recurrente para la animación."""
    if is_running:
        calculate_next_generation()
        # Programa esta función para que se ejecute de nuevo después del delay
        root.after(animation_delay, run_generation_loop)



# --- INICIALIZACIÓN DEL SCRIPT MODIFICADA ---
# Llamar a la función de carga de imágenes antes del mainloop
load_images() 
draw_grid()
root.mainloop()
root.mainloop()

# NOTA: La función de 'calcular_siguiente_generacion()' (las 4 reglas de Conway) no está incluida
# para mantener el enfoque en la integración BD/Tkinter, pero se implementaría en esta capa de Python.