#!/usr/bin/env python3
"""Selftest of carry.py, offline, on small made-up saves. Run: python3 src/RimMandrake/Utils/maptable/selftest_carry.py"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import carry as C      # noqa: E402


def save(tile="AAA", mark="Old Valley", region="Pan", nxt=100, home="Colony", people="<li>Zo</li>", extra="", at="17011,0", line="\n",
         toll="Zeddo's Toll", stock="<trader />", camp="", orbit="", thing=160):
    text = """<savegame><meta /><game><uniqueIDsManager><nextWorldFeatureID>%d</nextWorldFeatureID><nextWorldObjectID>%d</nextWorldObjectID></uniqueIDsManager><world>
<grid><layers><values>
<li Class="SurfaceLayer"><def>Surface</def><tileBiomeDeflate>
%s
</tileBiomeDeflate><tileMutatorDefsDeflate>%s</tileMutatorDefsDeflate>%s</li>
<li Class="OrbitLayer"><def>Orbit</def><tileBiomeDeflate>ORBIT</tileBiomeDeflate></li>
<li Class="SurfaceLayer"><def>Seafloor</def><tileBiomeDeflate>SEA</tileBiomeDeflate></li></values></layers></grid>
<worldPawns>%s</worldPawns>
<worldObjects>
<worldObjects>
<li Class="Settlement"><def>Settlement</def><tile>5,0</tile><ID>3</ID>%s<nameInt>%s</nameInt></li>%s
<li Class="Site"><def>Site</def><tile>6,0</tile><ID>4</ID></li>
<li Class="Settlement"><def>Settlement</def><tile>%s</tile><ID>154</ID><nameInt>%s</nameInt></li>%s
</worldObjects>
</worldObjects>
<features>
<features><li><name>%s</name></li></features>
</features>
<landmarks>
<landmarks><keys><li>1,0</li></keys><values><li><name>%s</name></li></values></landmarks>
</landmarks></world></game></savegame>""" % (nxt, thing, tile, tile, extra, people, stock, toll, camp, at, home, orbit, region, mark)
    return text.replace("\n", line)


def refused(full, small):
    try:
        C.carry(full, small)
    except C.CannotCarry:
        return True
    return False


def t_the_planet_comes_and_all_else_stays():
    for line in ("\n", "\r\n"):
        full = save(line=line)
        small = save(tile="BBB", mark="Two Cups", region="Cloudthief", nxt=101, home="Zeddo's Salvage Yard", people="")
        assert C.carry(full, small) == save(tile="BBB", mark="Two Cups", region="Cloudthief", nxt=101, home="Zeddo's Salvage Yard", line=line)


def t_a_settlement_that_holds_trader_stock_gets_its_name():
    stock = '<trader><stock><innerList><li Class="ThingWithComps"><id>7</id></li><li /></innerList></stock></trader>'
    want = save(toll="Toll Deep", stock=stock)
    assert not refused(save(stock=stock), save(toll="Toll Deep")), "trader stock in the full save refuses the whole carry"
    assert C.carry(save(stock=stock), save(toll="Toll Deep")) == want
    assert C.carry(save(stock=stock), save(toll="Toll Deep", stock=stock)) == want, "stock in both saves loses the name"


def t_a_settlement_after_one_with_no_name_gets_its_name():
    camp = '\n<li Class="Settlement"><def>Settlement</def><tile>7,0</tile><ID>9</ID></li>'
    assert C.carry(save(camp=camp), save(camp=camp, home="Deep Yard")) == save(camp=camp, home="Deep Yard")


def rock(ident, tile, kind="AsteroidBasic"):
    return '\n<li Class="SpaceMapParent"><def>%s</def><tile>%s,1</tile><ID>%d</ID></li>' % (kind, tile, ident)


def t_the_line_of_asteroids_comes():
    for line in ("\n", "\r\n"):
        full = save(orbit=rock(26, 7) + rock(30, 99, "Wreck") + rock(33, 8), line=line)
        small = save(tile="BBB", orbit=rock(26, 70) + rock(33, 8) + rock(160, 71) + rock(161, 72), thing=162)
        want = save(tile="BBB", orbit=rock(26, 70) + rock(30, 99, "Wreck") + rock(33, 8) + rock(160, 71) + rock(161, 72), thing=162, line=line)
        assert C.carry(full, small) == want


def t_no_asteroid_goes_on_the_place_of_another_thing():
    full = save(orbit=rock(26, 7) + rock(30, 70, "Wreck") + rock(33, 8) + rock(34, 71, "Wreck"))
    small = save(orbit=rock(26, 70) + rock(33, 9) + rock(160, 71) + rock(161, 72) + rock(162, 7), thing=163)
    want = save(orbit=rock(26, 7) + rock(30, 70, "Wreck") + rock(33, 9) + rock(161, 72) + rock(34, 71, "Wreck"), thing=163)
    assert C.carry(full, small) == want
    assert C.rocks_in_line(full, small, str)[1:] == (1, 3)


def t_asteroids_of_another_game_are_refused():
    full, more = save(orbit=rock(26, 7)), rock(160, 8) + rock(161, 9)
    assert not refused(full, save(orbit=rock(26, 7) + more, thing=162))
    assert refused(full, save(orbit=rock(27, 7) + more, thing=162)), "an asteroid of the full save that the small one lacks"
    assert refused(full, save(orbit=rock(26, 7) + rock(150, 8), thing=162)), "a new asteroid with a number that the full save gave out"
    assert refused(full, save(orbit=rock(26, 7) + more, thing=161)), "a new asteroid with a number that is not given out yet"


def t_the_same_planet_changes_nothing():
    assert C.carry(save(line="\r\n"), save(people="")) == save(line="\r\n")


def t_a_save_of_another_form_is_refused():
    assert refused(save(), save(extra="<tileNew>1</tileNew>")), "an array that the full save does not have"
    assert refused(save(), save(at="9,0")), "a settlement that moved"
    assert refused(save(), save().replace("<def>Surface</def>", "<def>Orbit</def>")), "a first layer that is not the planet"
    assert refused(save(), save().replace("nextWorldFeatureID", "nextOther")), "no number of the next region"


def t_a_save_that_is_there_is_never_written():
    with tempfile.TemporaryDirectory() as d:
        full, small, new = (os.path.join(d, n) for n in ("full.rws", "small.rws", "new.rws"))
        for p, s in ((full, save()), (small, save(tile="BBB"))):
            with open(p, "w", encoding="utf-8", newline="") as fh:
                fh.write(s)
        assert C.main([full, small, new]) == 0
        with open(new, encoding="utf-8", newline="") as fh:
            assert fh.read() == save(tile="BBB")
        for target in (new, full):
            try:
                C.main([full, small, target])
            except FileExistsError:
                continue
            raise AssertionError("%s was written over" % target)
        with open(full, encoding="utf-8", newline="") as fh:
            assert fh.read() == save()


def main():
    bad = 0
    for name, t in sorted(globals().items()):
        if name.startswith("t_"):
            try:
                t()
                print("PASS", name)
            except AssertionError as e:
                bad += 1
                print("FAIL %s: %s" % (name, e))
    print("RESULT: %s" % ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
