import sys
import tkinter as tk
import socket

if len(sys.argv) != 4:
    exit(f"Usage : {sys.argv[0]} label port button-port")

label = sys.argv[1]
port = int(sys.argv[2])
button_port = int(sys.argv[3])

# Create a socket
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(('localhost', port))
sock.setblocking(False)  # Set socket to non-blocking mode

# Create the main window
root = tk.Tk()
root.title(label)

def check_socket(sock):
    try:
        data, addr = sock.recvfrom(100)
        print(f"Received: {data.decode()}")
        set_color(data.decode())
    except BlockingIOError:
        pass
    # Schedule the next check
    root.after(100, check_socket, sock)

def send_button(_):
    try:
        sock.sendto(label.encode('ascii'), ('localhost', button_port))
    except Exception as err:
        pass
    
# Function to create a circle on a canvas
def create_circle(canvas, x, y, r, fill_color, tag):
    return canvas.create_oval(x - r, y - r, x + r, y + r, fill=fill_color, outline="", tags=tag)

def set_color(c):
    if c == 'G':
        canvas.itemconfig("red_circle", outline="red", fill="black")
        canvas.itemconfig("yellow_circle", outline="yellow", fill="black")
        canvas.itemconfig("green_circle", outline="green", fill="green")
    elif c == 'Y':
        canvas.itemconfig("red_circle", outline="red", fill="black")
        canvas.itemconfig("yellow_circle", outline="yellow", fill="yellow")
        canvas.itemconfig("green_circle", outline="green", fill="black")
    elif c == 'R':
        canvas.itemconfig("red_circle", outline="red", fill="red")
        canvas.itemconfig("yellow_circle", outline="yellow", fill="black")
        canvas.itemconfig("green_circle", outline="green", fill="black")

# Set the size of the canvas
canvas_width = 150
canvas_height = 270

# Create the canvas widget
canvas = tk.Canvas(root, width=canvas_width, height=canvas_height, bg="black")
canvas.pack()

# Calculate the center of the circles and radius
center_x = canvas_width // 2
radius = 30

# Define the y-coordinates for the three circles (red, yellow, green)
red_y = 30 + radius
yellow_y = red_y + 2 * radius
green_y = yellow_y + 2 * radius

# Draw the three circles with unique tags
create_circle(canvas, center_x, red_y, radius, "red", "red_circle")
create_circle(canvas, center_x, yellow_y, radius, "yellow", "yellow_circle")
create_circle(canvas, center_x, green_y, radius, "green", "green_circle")

# Draw a solid grey rectangle in the lower left corner
rect_x1 = 10
rect_y1 = canvas_height - 50
rect_x2 = 90
rect_y2 = canvas_height - 10
canvas.create_rectangle(rect_x1, rect_y1, rect_x2, rect_y2, fill="grey", tags="but")

# Draw the text "press" inside the rectangle
text_x = (rect_x1 + rect_x2) // 2
text_y = (rect_y1 + rect_y2) // 2
canvas.create_text(text_x, text_y, text="press", fill="white", tags="but")

# Put label at top
canvas.create_text(canvas_width // 2, 10, text=label, fill="white")

# Bind the toggle function to mouse clicks on the canvas
canvas.tag_bind("but", "<Button-1>", send_button)

set_color('R')

# Start checking the socket
root.after(100, check_socket, sock)

# Start the Tkinter event loop
root.mainloop()

