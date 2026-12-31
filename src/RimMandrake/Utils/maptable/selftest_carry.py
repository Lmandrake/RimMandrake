#!/usr/bin/env python3
"""Selftest of carry.py, offline, on small made-up saves. Run: python3 src/RimMandrake/Utils/maptable/selftest_carry.py"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import carry as C      # noqa: E402


def save(tile="AAA", mark="Old Valley", region="Pan", nxt=100, home="Colony", people="<li>Zo</li>", extra="", at="17011,0", line="\n",
         toll="Zeddo's Toll", stock="<trader />", camp=""):
    text = """<savegame><meta /><game><uniqueIDsManager><nextWorldFeatureID>%d</nextWorldFeatureID></uniqueIDsManager><world>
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
<li Class="Settlement"><def>Settlement</def><tile>%s</tile><ID>154</ID><nameInt>%s</nameInt></li>
</worldObjects>
</worldObjects>
<features>
<features><li><name>%s</name></li></features>
</features>
<landmarks>
<landmarks><keys><li>1,0</li></keys><values><li><name>%s</name></li></values></landmarks>
</landmarks></world></game></savegame>""" % (nxt, tile, tile, extra, people, stock, toll, camp, at, home, region, mark)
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
