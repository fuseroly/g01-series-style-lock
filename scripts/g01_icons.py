"""A small, original, two-tone vector icon library for schematic science figures.

Every icon is expressed with the same primitive vocabulary and is rendered by
BOTH the SVG and Pillow backends from a single definition. This is what keeps
icons in different figures pixel-identical without shipping binary files.

Colour tokens inside definitions are resolved by the renderer from the node's
semantic role: accent (role colour), light/mid (tints), dark (contract ink),
white (contract background). They are deliberately neutral pictograms, not
attempts to reproduce any supplied journal asset.
"""
from __future__ import annotations

C = "circle"
E = "ellipse"
R = "rect"
L = "line"
P = "poly"

ICONS: dict[str, list[tuple]] = {
    "cell": [
        (E, 50, 50, 43, 38, "light", "accent", 3.2),
        (C, 55, 51, 15, "accent", "none", 0),
        (C, 49, 46, 5, "mid", "none", 0),
        (C, 27, 37, 4, "mid", "none", 0),
        (C, 72, 68, 3.5, "mid", "none", 0),
    ],
    "nucleus": [
        (C, 50, 50, 38, "light", "accent", 3.2),
        (C, 51, 49, 13, "accent", "none", 0),
        (C, 27, 42, 3, "mid", "none", 0),
        (C, 70, 33, 3, "mid", "none", 0),
        (C, 74, 65, 3, "mid", "none", 0),
    ],
    "mitochondria": [
        (E, 50, 50, 44, 26, "light", "accent", 3.2),
        (P, [(17, 54), (27, 36), (37, 60), (48, 40), (59, 61), (70, 41), (83, 54)], None, "accent", 4.0, False),
        (C, 28, 62, 2.5, "mid", "none", 0),
        (C, 61, 34, 2.5, "mid", "none", 0),
    ],
    "dna": [
        (P, [(10, 35), (22, 24), (34, 36), (47, 62), (60, 74), (73, 62), (86, 36), (90, 35)], None, "accent", 4.2, False),
        (P, [(10, 65), (22, 76), (34, 64), (47, 38), (60, 26), (73, 38), (86, 64), (90, 65)], None, "dark", 4.2, False),
        (L, 30, 31, 30, 69, "mid", 2.6),
        (L, 44, 43, 44, 57, "mid", 2.6),
        (L, 57, 43, 57, 57, "mid", 2.6),
        (L, 71, 31, 71, 69, "mid", 2.6),
    ],
    "rna": [
        (P, [(8, 54), (20, 34), (32, 54), (44, 74), (56, 54), (68, 34), (80, 54), (92, 40)], None, "accent", 4.4, False),
        (L, 20, 38, 20, 25, "dark", 3.0),
        (L, 32, 58, 32, 44, "dark", 3.0),
        (L, 44, 78, 44, 63, "dark", 3.0),
        (L, 56, 58, 56, 43, "dark", 3.0),
        (L, 68, 38, 68, 24, "dark", 3.0),
        (L, 80, 58, 80, 43, "dark", 3.0),
        (C, 8, 54, 4.5, "accent", "none", 0),
    ],
    "protein": [
        (C, 34, 42, 21, "light", "accent", 3.0),
        (C, 58, 34, 20, "light", "accent", 3.0),
        (C, 66, 58, 22, "light", "accent", 3.0),
        (C, 42, 67, 21, "light", "accent", 3.0),
        (P, [(30, 44), (40, 32), (54, 28), (68, 38), (72, 54), (60, 68), (44, 70), (32, 58)], "light", None, 0, True),
        (P, [(30, 44), (41, 52), (38, 68)], None, "accent", 3.0, False),
        (P, [(41, 52), (58, 46), (66, 60)], None, "accent", 3.0, False),
        (C, 41, 52, 4, "accent", "none", 0),
        (C, 58, 46, 4, "accent", "none", 0),
    ],
    "antibody": [
        (P, [(50, 88), (50, 55), (28, 32)], None, "accent", 9.5, False),
        (P, [(50, 55), (72, 32)], None, "accent", 9.5, False),
        (P, [(50, 88), (50, 55)], None, "accent", 9.5, False),
        (C, 50, 55, 5, "light", "none", 0),
        (L, 24, 28, 20, 24, "dark", 3.0),
        (L, 76, 28, 80, 24, "dark", 3.0),
    ],
    "bacterium": [
        (E, 46, 50, 34, 23, "light", "accent", 3.2),
        (P, [(78, 52), (86, 42), (92, 56), (98, 45)], None, "accent", 3.2, False),
        (C, 32, 48, 4, "accent", "none", 0),
        (C, 46, 56, 5, "mid", "none", 0),
        (C, 60, 45, 3, "accent", "none", 0),
        (C, 68, 57, 2.5, "mid", "none", 0),
    ],
    "virus": [
        (C, 50, 50, 27, "light", "accent", 3.2),
        (C, 50, 50, 12, "mid", "accent", 2.5),
        (C, 50, 50, 4, "accent", "none", 0),
        (L, 50, 8, 50, 21, "accent", 3.2), (C, 50, 7, 4, "accent", "none", 0),
        (L, 50, 79, 50, 92, "accent", 3.2), (C, 50, 93, 4, "accent", "none", 0),
        (L, 8, 50, 21, 50, "accent", 3.2), (C, 7, 50, 4, "accent", "none", 0),
        (L, 79, 50, 92, 50, "accent", 3.2), (C, 93, 50, 4, "accent", "none", 0),
        (P, [(23, 23), (30, 30)], None, "accent", 3.2, False), (C, 20, 20, 4, "accent", "none", 0),
        (P, [(77, 23), (70, 30)], None, "accent", 3.2, False), (C, 80, 20, 4, "accent", "none", 0),
        (P, [(23, 77), (30, 70)], None, "accent", 3.2, False), (C, 20, 80, 4, "accent", "none", 0),
        (P, [(77, 77), (70, 70)], None, "accent", 3.2, False), (C, 80, 80, 4, "accent", "none", 0),
    ],
    "neuron": [
        (C, 36, 50, 21, "light", "accent", 3.2),
        (C, 36, 50, 7, "accent", "none", 0),
        (P, [(18, 44), (8, 30), (15, 19)], None, "accent", 3.2, False),
        (P, [(24, 31), (18, 18), (27, 10)], None, "accent", 3.2, False),
        (P, [(20, 60), (9, 76), (18, 89)], None, "accent", 3.2, False),
        (P, [(56, 50), (74, 50), (90, 50)], None, "accent", 3.6, False),
        (P, [(74, 50), (84, 38), (94, 36)], None, "accent", 3.0, False),
        (P, [(74, 50), (84, 62), (94, 64)], None, "accent", 3.0, False),
        (C, 94, 36, 4, "accent", "none", 0), (C, 94, 64, 4, "accent", "none", 0), (C, 95, 50, 4, "accent", "none", 0),
    ],
    "brain": [
        (C, 38, 40, 23, "light", "accent", 3.2),
        (C, 62, 40, 23, "light", "accent", 3.2),
        (C, 50, 56, 23, "light", "accent", 3.2),
        (P, [(50, 26), (50, 75)], None, "accent", 3.0, False),
        (P, [(29, 35), (38, 42), (33, 51)], None, "accent", 2.6, False),
        (P, [(26, 51), (38, 55), (42, 66)], None, "accent", 2.6, False),
        (P, [(71, 35), (62, 42), (67, 51)], None, "accent", 2.6, False),
        (P, [(74, 51), (62, 55), (58, 66)], None, "accent", 2.6, False),
        (P, [(50, 79), (50, 91)], None, "dark", 4.0, False),
    ],
    "heart": [
        (C, 35, 38, 21, "accent", "accent", 3.0),
        (C, 65, 38, 21, "accent", "accent", 3.0),
        (P, [(16, 47), (50, 92), (84, 47)], "accent", "accent", 3.0, True),
        (P, [(30, 34), (34, 48), (46, 58), (54, 73)], None, "light", 3.2, False),
    ],
    "lung": [
        (E, 32, 57, 20, 33, "light", "accent", 3.2),
        (E, 68, 57, 20, 33, "light", "accent", 3.2),
        (P, [(50, 80), (50, 37), (43, 25)], None, "accent", 3.6, False),
        (P, [(50, 37), (57, 25)], None, "accent", 3.6, False),
        (L, 50, 56, 32, 47, "accent", 3.0), (L, 50, 62, 31, 68, "accent", 2.6),
        (L, 50, 56, 68, 47, "accent", 3.0), (L, 50, 62, 69, 68, "accent", 2.6),
        (P, [(22, 50), (17, 63), (24, 74)], None, "mid", 2.2, False),
        (P, [(78, 50), (83, 63), (76, 74)], None, "mid", 2.2, False),
    ],
    "liver": [
        (P, [(12, 42), (31, 31), (56, 31), (79, 39), (92, 53), (83, 71), (58, 76), (33, 66), (14, 57)], "light", "accent", 3.2, True),
        (P, [(16, 45), (36, 40), (47, 52), (38, 62)], None, "mid", 2.8, False),
        (C, 67, 64, 7, "accent", "none", 0),
    ],
    "kidney": [
        (E, 54, 50, 29, 38, "light", "accent", 3.2),
        (C, 35, 50, 19, "white", "none", 0),
        (P, [(35, 55), (46, 72), (54, 82)], None, "accent", 4.0, False),
        (P, [(28, 45), (39, 43), (44, 54)], None, "accent", 3.0, False),
    ],
    "flask": [
        (R, 39, 10, 22, 30, 4, "light", "accent", 3.0),
        (P, [(40, 36), (19, 83), (25, 90), (75, 90), (81, 83), (60, 36)], "light", "accent", 3.2, True),
        (P, [(30, 67), (70, 67), (76, 84), (72, 87), (28, 87), (24, 84)], "accent", "none", 0, True),
        (C, 44, 58, 3.5, "white", "none", 0), (C, 56, 51, 2.8, "white", "none", 0), (C, 62, 76, 3.2, "mid", "none", 0),
        (L, 36, 19, 64, 19, "accent", 3.2),
    ],
    "test_tube": [
        (R, 36, 20, 28, 68, 14, "light", "accent", 3.2),
        (R, 36, 52, 28, 36, 14, "mid", "none", 0),
        (L, 38, 56, 62, 56, "accent", 2.2),
        (R, 33, 8, 34, 12, 5, "accent", "none", 0),
        (L, 43, 34, 57, 34, "accent", 2.2), (L, 43, 40, 57, 40, "accent", 2.2),
    ],
    "petri_dish": [
        (E, 50, 57, 42, 25, "light", "accent", 3.2),
        (E, 50, 52, 42, 25, "white", "accent", 2.2),
        (E, 50, 57, 34, 18, "light", "accent", 1.8),
        (C, 36, 56, 4, "accent", "none", 0), (C, 50, 62, 3, "accent", "none", 0),
        (C, 61, 52, 5, "mid", "none", 0), (C, 69, 62, 2.5, "accent", "none", 0), (C, 45, 48, 2.5, "mid", "none", 0),
    ],
    "syringe": [
        (R, 21, 42, 48, 17, 3, "light", "accent", 3.0),
        (R, 14, 38, 8, 25, 2, "accent", "none", 0),
        (L, 22, 50, 8, 50, "dark", 3.2),
        (L, 8, 40, 8, 60, "dark", 3.6),
        (P, [(69, 50), (93, 50)], None, "dark", 3.0, False),
        (R, 34, 41, 4, 19, 1, "mid", "none", 0), (R, 44, 41, 4, 19, 1, "mid", "none", 0), (R, 54, 41, 4, 19, 1, "mid", "none", 0),
        (R, 22, 45, 25, 11, 2, "accent", "none", 0),
    ],
    "pill": [
        (R, 13, 37, 74, 26, 13, "light", "accent", 3.2),
        (R, 50, 37, 37, 26, 13, "accent", "none", 0),
        (L, 50, 37, 50, 63, "accent", 2.0),
        (L, 24, 45, 39, 45, "white", 2.6),
    ],
    "drop": [
        (C, 50, 63, 26, "accent", "accent", 3.0),
        (P, [(50, 10), (27, 57), (73, 57)], "accent", "accent", 3.0, True),
        (P, [(38, 66), (41, 54), (47, 48)], None, "white", 3.0, False),
    ],
    "molecule": [
        (P, [(50, 18), (75, 32), (75, 60), (50, 74), (25, 60), (25, 32)], "light", "accent", 3.2, True),
        (P, [(25, 32), (12, 22), (8, 20)], None, "accent", 3.0, False),
        (P, [(75, 60), (86, 74), (90, 84)], None, "accent", 3.0, False),
        (P, [(50, 74), (50, 92)], None, "dark", 3.0, False),
        (C, 8, 19, 5, "accent", "none", 0), (C, 90, 85, 5, "accent", "none", 0), (C, 50, 93, 5, "dark", "none", 0),
        (C, 50, 18, 4.5, "accent", "none", 0), (C, 75, 32, 4.5, "accent", "none", 0),
        (C, 75, 60, 4.5, "accent", "none", 0), (C, 50, 74, 4.5, "accent", "none", 0),
        (C, 25, 60, 4.5, "accent", "none", 0), (C, 25, 32, 4.5, "accent", "none", 0),
    ],
    "atom": [
        (C, 50, 50, 10, "accent", "none", 0),
        (E, 50, 50, 42, 16, None, "accent", 2.8),
        (E, 50, 50, 16, 42, None, "accent", 2.8),
        (C, 82, 38, 4.5, "dark", "none", 0), (C, 25, 65, 4.5, "accent", "none", 0), (C, 56, 86, 4.5, "dark", "none", 0),
    ],
    "leaf": [
        (P, [(16, 76), (20, 44), (40, 22), (82, 15), (80, 55), (58, 80), (30, 82)], "light", "accent", 3.2, True),
        (P, [(15, 88), (38, 64), (56, 44), (70, 29)], None, "accent", 3.2, False),
        (P, [(38, 64), (38, 45)], None, "mid", 2.4, False), (P, [(53, 48), (67, 52)], None, "mid", 2.4, False),
    ],
    "membrane": [
        (C, 14, 34, 6.5, "accent", "none", 0), (C, 32, 34, 6.5, "mid", "none", 0), (C, 50, 34, 6.5, "accent", "none", 0), (C, 68, 34, 6.5, "mid", "none", 0), (C, 86, 34, 6.5, "accent", "none", 0),
        (L, 12, 41, 17, 54, "accent", 2.4), (L, 16, 41, 11, 54, "accent", 2.4),
        (L, 30, 41, 35, 54, "mid", 2.4), (L, 34, 41, 29, 54, "mid", 2.4),
        (L, 48, 41, 53, 54, "accent", 2.4), (L, 52, 41, 47, 54, "accent", 2.4),
        (L, 66, 41, 71, 54, "mid", 2.4), (L, 70, 41, 65, 54, "mid", 2.4),
        (L, 84, 41, 89, 54, "accent", 2.4), (L, 88, 41, 83, 54, "accent", 2.4),
        (C, 14, 66, 6.5, "accent", "none", 0), (C, 32, 66, 6.5, "mid", "none", 0), (C, 50, 66, 6.5, "accent", "none", 0), (C, 68, 66, 6.5, "mid", "none", 0), (C, 86, 66, 6.5, "accent", "none", 0),
        (L, 12, 73, 17, 86, "accent", 2.4), (L, 16, 73, 11, 86, "accent", 2.4),
        (L, 30, 73, 35, 86, "mid", 2.4), (L, 34, 73, 29, 86, "mid", 2.4),
        (L, 48, 73, 53, 86, "accent", 2.4), (L, 52, 73, 47, 86, "accent", 2.4),
        (L, 66, 73, 71, 86, "mid", 2.4), (L, 70, 73, 65, 86, "mid", 2.4),
        (L, 84, 73, 89, 86, "accent", 2.4), (L, 88, 73, 83, 86, "accent", 2.4),
    ],
    "receptor": [
        (P, [(28, 82), (28, 52), (22, 40), (28, 29), (38, 38), (43, 53), (43, 82)], "light", "accent", 3.2, True),
        (P, [(57, 82), (57, 53), (62, 38), (72, 29), (78, 40), (72, 52), (72, 82)], "light", "accent", 3.2, True),
        (C, 50, 20, 7, "accent", "none", 0),
        (L, 16, 84, 84, 84, "dark", 3.4),
    ],
    "ion_channel": [
        (P, [(34, 88), (34, 52), (42, 28), (50, 20), (58, 28), (66, 52), (66, 88)], "light", "accent", 3.2, True),
        (P, [(50, 20), (50, 50), (42, 66), (42, 88)], None, "accent", 3.0, False),
        (C, 50, 12, 5, "mid", "none", 0), (C, 42, 6, 3, "accent", "none", 0),
        (L, 14, 88, 86, 88, "dark", 3.4),
    ],
    "sun": [
        (C, 50, 50, 19, "accent", "accent", 3.0),
        (C, 50, 50, 11, "mid", "none", 0),
        (L, 50, 8, 50, 20, "accent", 3.6), (L, 50, 80, 50, 92, "accent", 3.6),
        (L, 8, 50, 20, 50, "accent", 3.6), (L, 80, 50, 92, 50, "accent", 3.6),
        (L, 20, 20, 28, 28, "accent", 3.6), (L, 72, 72, 80, 80, "accent", 3.6),
        (L, 20, 80, 28, 72, "accent", 3.6), (L, 72, 28, 80, 20, "accent", 3.6),
    ],
    "bolt": [
        (P, [(58, 6), (24, 54), (46, 54), (38, 94), (78, 42), (54, 42), (69, 6)], "accent", "accent", 2.4, True),
    ],
    "gear": [
        (C, 50, 50, 29, "light", "accent", 3.2),
        (C, 50, 50, 11, "white", "accent", 2.8),
        (R, 44, 7, 12, 18, 3, "accent", "none", 0), (R, 44, 75, 12, 18, 3, "accent", "none", 0),
        (R, 7, 44, 18, 12, 3, "accent", "none", 0), (R, 75, 44, 18, 12, 3, "accent", "none", 0),
        (R, 15, 15, 11, 22, 3, "mid", "none", 0), (R, 74, 63, 11, 22, 3, "mid", "none", 0),
        (R, 15, 63, 22, 11, 3, "mid", "none", 0), (R, 63, 15, 22, 11, 3, "mid", "none", 0),
    ],
    "network": [
        (P, [(50, 50), (20, 22)], None, "accent", 3.0, False), (P, [(50, 50), (82, 24)], None, "accent", 3.0, False),
        (P, [(50, 50), (18, 74)], None, "accent", 3.0, False), (P, [(50, 50), (80, 78)], None, "accent", 3.0, False),
        (P, [(50, 50), (50, 88)], None, "dark", 3.0, False),
        (C, 50, 50, 14, "accent", "none", 0),
        (C, 20, 22, 9, "light", "accent", 2.8), (C, 82, 24, 9, "light", "accent", 2.8),
        (C, 18, 74, 9, "light", "accent", 2.8), (C, 80, 78, 9, "light", "accent", 2.8),
        (C, 50, 89, 7, "dark", "none", 0),
    ],
    "document": [
        (P, [(22, 10), (62, 10), (80, 28), (80, 90), (22, 90)], "light", "accent", 3.2, True),
        (P, [(62, 10), (62, 28), (80, 28)], None, "accent", 3.0, False),
        (L, 32, 42, 68, 42, "accent", 2.8), (L, 32, 55, 68, 55, "mid", 2.8), (L, 32, 68, 60, 68, "mid", 2.8), (L, 32, 79, 52, 79, "mid", 2.8),
    ],
    "database": [
        (E, 50, 22, 33, 12, "accent", "none", 0),
        (R, 17, 22, 66, 56, 0, "light", "none", 0),
        (E, 50, 78, 33, 12, "mid", "none", 0),
        (L, 17, 22, 17, 78, "accent", 3.2), (L, 83, 22, 83, 78, "accent", 3.2),
        (E, 50, 22, 33, 12, None, "accent", 3.2),
        (P, [(17, 41), (33, 48), (50, 50), (67, 48), (83, 41)], None, "accent", 2.6, False),
        (P, [(17, 59), (33, 66), (50, 68), (67, 66), (83, 59)], None, "accent", 2.6, False),
    ],
    "chart": [
        (P, [(16, 12), (16, 86), (90, 86)], None, "dark", 3.4, False),
        (R, 28, 58, 12, 24, 2, "mid", "none", 0),
        (R, 48, 42, 12, 40, 2, "accent", "none", 0),
        (R, 68, 24, 12, 58, 2, "mid", "none", 0),
    ],
    "check": [
        (C, 50, 50, 38, "light", "accent", 3.2),
        (P, [(27, 51), (43, 67), (74, 34)], None, "accent", 7.5, False),
    ],
    "warning": [
        (P, [(50, 10), (94, 86), (6, 86)], "light", "accent", 3.2, True),
        (L, 50, 35, 50, 61, "accent", 6.0),
        (C, 50, 73, 4.2, "accent", "none", 0),
    ],
    "lightbulb": [
        (C, 50, 39, 27, "light", "accent", 3.2),
        (P, [(37, 63), (39, 78), (61, 78), (63, 63)], "mid", "accent", 3.0, False),
        (L, 40, 86, 60, 86, "accent", 3.4),
        (P, [(43, 42), (47, 30), (53, 30), (57, 42)], None, "accent", 3.0, False),
    ],
    "shield": [
        (P, [(50, 8), (84, 20), (82, 55), (70, 76), (50, 92), (30, 76), (18, 55), (16, 20)], "light", "accent", 3.2, True),
        (P, [(34, 50), (46, 61), (68, 37)], None, "accent", 6.0, False),
    ],
    "target": [
        (C, 50, 50, 40, "light", "accent", 3.2), (C, 50, 50, 26, "white", "accent", 3.0), (C, 50, 50, 12, "accent", "none", 0),
        (L, 50, 4, 50, 24, "dark", 3.4), (L, 88, 50, 76, 50, "dark", 4.0), (L, 50, 84, 50, 73, "dark", 3.4), (L, 22, 50, 12, 50, "dark", 4.0),
    ],
    "thermometer": [
        (R, 42, 12, 16, 56, 8, "light", "accent", 3.0),
        (C, 50, 76, 17, "accent", "accent", 3.0),
        (L, 50, 34, 50, 72, "accent", 5.0),
        (L, 66, 22, 76, 22, "accent", 2.6), (L, 66, 34, 74, 34, "accent", 2.6), (L, 66, 46, 76, 46, "accent", 2.6),
    ],
    "clock": [
        (C, 50, 50, 39, "light", "accent", 3.2),
        (P, [(50, 24), (50, 50), (69, 61)], None, "accent", 4.2, False),
        (C, 50, 50, 4, "accent", "none", 0),
    ],
}

ALIASES = {
    "mitochondrion": "mitochondria", "dna_helix": "dna", "double_helix": "dna",
    "protein_blob": "protein", "immunoglobulin": "antibody", "bacteria": "bacterium",
    "virion": "virus", "nerve_cell": "neuron", "red_blood_cell": "cell", "erythrocyte": "cell",
    "erlenmeyer_flask": "flask", "beaker": "flask", "vial": "test_tube", "tube": "test_tube",
    "petri": "petri_dish", "culture_dish": "petri_dish", "capsule": "pill", "droplet": "drop",
    "water_drop": "drop", "hexagon": "molecule", "chemical": "molecule", "orbit": "atom",
    "bilayer": "membrane", "lipid_bilayer": "membrane", "channel": "ion_channel",
    "gprotein_receptor": "receptor", "gpcr": "receptor", "ray": "sun", "lightning": "bolt",
    "energy": "bolt", "cog": "gear", "nodes": "network", "file": "document", "report": "document",
    "data": "database", "bar_chart": "chart", "graph": "chart", "bulb": "lightbulb", "idea": "lightbulb",
    "protection": "shield", "goal": "target", "temperature": "thermometer", "time": "clock",
}


def canonical_icon_name(name: str) -> str:
    key = str(name).strip().lower().replace(" ", "_").replace("-", "_")
    return ALIASES.get(key, key)


def available_icons() -> list[str]:
    return sorted(ICONS)
