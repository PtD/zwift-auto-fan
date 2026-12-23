# 3D modelling with Fusion

Whenever you create a 3D model with Fusion, do it with a parametric (not direct) modelling.


# PCB Routing

This board will be manufactured by DYI copper etching with FeCl3. This means:
- We want it single sided, with traces only on the bottom layer
- It's impossible to ensure connection between through-hole legs on the top layer
- Nets that can't be fit on the bottom, need to be connected with jumper wires on the top layer 
- These jumper wires need dedicated vias, these vias should be put **outside** of the footprints of the components
- We need to minimize the count of jumper wires 
- You can rotate and move components to minimize the length of the tracks and the reqired vias
- Leave enough gap for isolation cut, we'll cut that manually
- Minimizing board area is a plus; if it fits 100x80 mm it will be great
- The tracks should be at least 0.6mm wide, 1mm and up is **strongly** preferrable
- The vias should be at least 2.2mm in diameter
- The pads should be ideally as big as the place allows ideally 2.2mm or more in diameter, except where they'll overlap with other pads

