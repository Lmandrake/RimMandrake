"""The five complete pairings in the comparison."""
from field import FieldSmoke, GraphSmoke
from gas import GasSmoke
from kernel import KernelFire
from plumes import PlumeSmoke
from vanilla import VanillaFire

ENGINES = {
    "a": ("A · Vanilla Stretched", VanillaFire, GasSmoke),
    "b": ("B · Field", VanillaFire, FieldSmoke),
    "c": ("C · Plumes and Rooms", VanillaFire, PlumeSmoke),
    "d": ("D · Kernel", KernelFire, GraphSmoke),
    "e": ("E · Kernel edge + Plumes", KernelFire, PlumeSmoke),
}
