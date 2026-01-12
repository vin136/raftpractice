# Project 2 - Event Driven Programming

One challenge in Raft is that there are many different things happening
all at once--messages, timers, concurrency, etc.   To get a better handle
on what might be involved, it can be useful to first look at something
much simpler.   Although not directly related to the Raft algorithm,
the programming techniques worked out here may prove useful for later.

## A Traffic Signal

You have been been tasked with writing the control software for a
traffic signal.  So, let's think about traffic signal for a
moment.  First, there are the lights shown to drivers:

![](images/trafficlight.png)

The signal shows a single color in each of four directions.  However, for a
simple signal like this, opposite directions are usually locked together.
Therefore, you can assume that there are just two directions (e.g., NORTH-SOUTH,
and EAST-WEST).  The lights change colors on a timer.

Suppose that the traffic signal also has pedestrian
push buttons to shorten the cycle. For example:

![](images/trafficbutton.png)

The effect of pressing a button is to make a green light transition to red early,
but only if the light has been green for at least 15 seconds.

### Operational States

A traffic signal operates by stepping through a specific sequence of
timed states wherein the lights change colors.  However, the
pedestrian button alters the timing of the cycle.  Here's an example
of a possible state cycle:

![](images/trafficstates2.png)

In this diagram, the light shows green for 30 seconds in one direction
and 60 seconds in the other.  Yellow lights always show for 5 seconds
as the light changes.  Pedestrian buttons shorten the light cycle
time, but lights still must show green for at least 15 seconds before
changing (i.e., pressing the button won't cause the light to instantly
change if it just became green).

Note: The light follows the traffic signal conventions used in the
United States.  There is a yellow (or amber) light that shows as a
light changes from green to red.  However, no yellow light is shown
when a light transitions from red to green.

### Some Light-Building Components

Suppose that you're given a collection of pre-built components for
constructing a traffic light.  For reasons unknown, these components are
internet-enabled and written in Python (okay, a really bad idea, but work with me). 

In the directory `traffic/` you'll find a file `light.py`.  This is a
UDP-controlled light module.  In a separate terminal window, run it:

```
bash $ python3 light.py EW 10000 20000
East-West: R
```

In this command, `EW` is a label to identify the light, 10000 is a
network port number on which the light receives color change messages,
and 20000 is the network port of a program that receives button press
messages.

This program should launch a small graphical user interface that shows
a traffic light like this:

![](images/lightgui.png)

**NOTE** If you get an error instead, try running the
`traffic/textlight.py` program instead.  This has the same
functionality, but runs entirely within a text terminal.

Now, in a completely separate terminal session, open up an interactive Python
session and send it some messages to change the light color:

```
>>> from socket import socket, AF_INET, SOCK_DGRAM
>>> sock = socket(AF_INET, SOCK_DGRAM)
>>> sock.bind(('localhost', 20000))
>>> sock.sendto(b'G', ('localhost', 10000))
>>>
```

You should see the light change color.  Try sending messages
such as `b'R'`, `b'Y'`, `b'G'`.  Note: the `b'...'` syntax indicates
a byte-string (the light expects to receive messages containing
'R', 'Y', or 'G' encoded as ASCII).

If you are using a programming language other than Python, you should
still be able to communicate with the light.  Consult the documentation
to find out how to open a UDP socket and use that socket to send
the `'R'`, `'G'`, and `'Y'` messages.  The light should change.

To receive a button press, you need to receive data on the socket
you just created.  For example:

```
>>> sock.recvfrom(100)      # Blocks until button is pressed
(b'EW', ('127.0.0.1', 10000))
>>>
```

Clicking on "press" in the user interface should cause a message
to be returned as shown (alternatively, you can press "return"
in the `textlight.py` program).

To support the light in the North-South direction, launch another
copy of the `light.py` program from a separate terminal like this:

```
bash % python3 light.py NS 11000 20000
```

You should be able to send it a color change message as well:

```
>>> sock.sendto(b'G', ('localhost', 11000))
>>>
```

Although the lights can be independently controlled, your software
will need to be careful to make sure they're coordinated. For example,
you wouldn't want to show "green" in both directions.

### Your Task

Your task is to write the control software and runtime environment for
the traffic light described in this problem. Specifically, here's the
light configuration:

1. A single East-West light
2. A single North-South light
3. A push button (NS) to change the East-West light from green to red.
4. A push button (EW) to change the North-South light from green to red.

Here are the behaviors that need to be encoded in your solution:

1.  The East-West light stays green for 30 seconds.
2.  The North-South light stays green for 60 seconds. 
3.  Yellow lights always last 5 seconds.
4.  A push-button causes the corresponding light to change immediately
    if it has been green for more than 15 seconds.  If less than 15
    seconds have elapsed, the button press is remembered and the light
    will change once it has been green for 15 seconds.

The final product is to be a single program such as `traffic.py` that
runs the traffic signal.  

### How to Proceed

To solve this problem, it first helps to understand that there are
number of things happening concurrently.  First, there is time
evolution.  So, somehow your controller needs to keep an internal
clock to manage light cycle times.  Second, there are outgoing
messages that need to be sent to lights to change their color.
Finally, there are incoming events (the button press).  These are
unpredictable and may happen at any time.  So, the controller also
needs to watch for this and alter the timing as needed.

A common solution approach is to base the software around the
idea of an event queue or channel.   Essentially, "events" such
as clock ticks and button presses get put onto a queue.   A
centralized control loop then reads these events from the queue
one-by-one and directs the resulting operation of the traffic signal.
Multiple threads may be used to feed events into the queue.

Also, rely on your own experience with traffic signals.  Ultimately,
your code should try to mimic the real world.  If it's working, you
should see the lights and buttons behaving as they do on a real
traffic signal.

## A Note on Configuration

The configuration of the whole traffic light system is rather
complicated.  For example, you'll have two `light.py` programs running
at the same time as your controller when in operation.  This makes
testing and debugging all the more challenging.  In fact, it might be
challenging just to put everything together in your IDE or terminal as
you'll need to be running at least 3 programs at once.  Figuring out
how to manage this complexity is part of the project because
running/debugging Raft is even worse.

## A Note about Coding

You should NOT have to modify the `light.py` programs.
Your work should be solely focused on the `traffic.py` file.  If you
are working in a different language than Python, you should
create some kind equivalent "traffic" program.   Note: you should
not have to rewrite the `light.py` program--as long as you can
communicate on the network and run that program, anything
should be able to communicate with it.

## A Note about Testing

How can you structure the code to make it testable and debuggable?
Is there any way that you can separate the implementation into
components that can be more easily reasoned about?   Part of
the project is about managing complexity.  Making the code testable
is certainly part of that.
