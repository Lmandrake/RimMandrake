"""Three equal air stores in a roofed room. The door exchanges at head height."""
from model import inside

class RoomSmoke:
    def __init__(self):
        self.layers = [0., 0., 0.]  # floor, head, roof concentration

    def indoors(self, world, cell):
        room = world.room
        return room and room.contains(cell)

    def split_sources(self, sim, emitters, work):
        room_input = 0.
        outside = []
        for cell, amount in emitters:
            if self.indoors(sim.world, cell):
                room_input += amount
            else:
                outside.append((cell, amount))
            if work:
                work.charge(2, cell)
        return room_input, outside

    def exchange(self, world, amount, exterior_density, withdraw, work):
        room = world.room
        if room is None:
            return ()
        floor, head, roof = self.layers
        volume = room.area / 6
        roof += amount / volume
        # Downward mixing accelerates as the upper store fills.
        down = max(0, roof - head) * (.025 + .10 * min(1, roof))
        low = (head - floor) * .021
        floor += low
        head += down - low
        roof -= down
        doors = [(room.outside, 1.)] if world.door_open or room.door in world.breaches else []
        for x, y in sorted(world.breaches):
            if (x, y) == room.door:
                continue
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                inner = x - dx, y - dy
                outer = x + dx, y + dy
                if room.contains(inner) and inside(outer) and not world.blocks_air(outer):
                    doors.append((outer, .25))
        flux = []
        # Door capacity is calibrated at the shared head-height harm threshold.
        # Limit exchange by the room store so many breaches cannot make negative mass.
        for cell, share in doors:
            outside = .20 * exterior_density(cell)
            exchange = min(head * volume, (head - outside) * 2.0 * share)
            if exchange < 0:
                exchange = -withdraw(cell, -exchange)
            head -= exchange / volume
            if exchange > 0:
                flux.append((cell, exchange))
            if work:
                work.charge(8, cell)
        self.layers[:] = [floor * .9996, head * .9996, roof * .9996]
        if work:
            work.charge(18)
        return flux

    def density(self, cell, world, work=None):
        if self.indoors(world, cell):
            if work:
                work.charge(1, cell)
            return self.layers[1]
        return self.outdoor_density(cell, work)
