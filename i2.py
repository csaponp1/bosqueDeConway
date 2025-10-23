from tkinter import * #importar la librería con todo
root = Tk() #Creación del objeto root.
#Parametros visuales que tiene un label incluye NW CENTER SE

frame1 = Frame(root)
frame1.pack()

entry = Entry(frame1)
entry.pack(side=RIGHT)

label = Label(frame1, text="Nombre")
label.pack(side=LEFT)

frame2 = Frame(root)
frame2.pack()

entry2 = Entry(frame2)
entry2.pack(side=RIGHT)

label2 = Label(frame2, text="Apellidos")
label2.pack(side=LEFT)

root.mainloop()
#Necesito un campo de texto.

#Datos para ingresar en el campo de texto.
#Un label a la izquierda
