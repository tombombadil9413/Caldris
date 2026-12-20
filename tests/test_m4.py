import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from authoring.character_example import content,draft,ref
from engine import author,characters as c,encounter,equipment as eq,kernel as k,portable
from test_m3 import Faces,HARM


def records():
    pack=content()
    by={r["kind"]:r for r in pack}
    def edit(kind,**changes): by[kind]["data"].update(changes)
    edit("equipment",workshop=dict(facility="bench",grade="basic",batch_limit=4),
         container=dict(mass_g=1000,volume_ml=1000,spatial=True),volume_ml=100,base_durability=80)
    edit("material",price_c=2,mass_g=100,volume_ml=100)
    edit("weapon",damage=dict(count=1,sides=6),damage_type="slashing",base_durability=100,properties=["two-handed"],
         profile=dict(id=by["weapon"]["id"],revision=by["weapon"]["version"],name=by["weapon"]["name"],skill="bladed"))
    edit("consumable",uses=1,use=dict(pool="sp",count=1,sides=4,flat=1,rounding="down"))
    edit("enchantment",tier=1,item_capacity=2,wearer_load=2,binding=dict(scope="wearer",group="synthetic spirit",attribute="SPI",bonus=2))
    plan=dict(type="craft",tier=0,quality_limit="fine",attribute="INT",base_dc=10,mp=0,severe="lose_inputs",exceptional="improve",extraordinary="improve")
    edit("recipe",inputs=[dict(entry=ref("material"),count=2)],outputs=[dict(entry=ref("consumable"),count=1)],
         work_seconds=60,skill="Smithing",facility="bench",production=plan)
    for kind,skill,seconds in (("alchemy","Alchemy",900),("enchant","Enchanting",7200),("repair","Smithing",60)):
        r=copy.deepcopy(by["recipe"]);r["id"]=ref(kind)["id"];d=r["data"];p=d["production"]
        p.update(type=kind);d.update(skill=skill,work_seconds=seconds)
        if kind=="alchemy": p["base_dc"]=5
        if kind=="enchant": p.update(tier=1,mp=2,binding=ref("enchantment"));d["outputs"]=[]
        if kind=="repair": p.update(repair_points=25,vessel_entry=ref("weapon"));d["outputs"]=[]
        pack.append(r)
    by["origin"]["data"]["gear"]=[ref(x) for x in ("equipment","material","weapon","shield")]
    return pack


class M4(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
        k.init(self.root/"db",True);self.db=k.connect(self.root/"db");self.addCleanup(self.db.close)
        author.author_import(self.db,records())
        self.make("pc")

    def make(self,key):
        gear=[dict(entry=ref(kind),count=count) for kind,count in (("equipment",1),("material",15),("weapon",1),("shield",1))]
        doc={**draft(),"gear":gear,"skill_ranks":{"Enchanting":1}}
        self.tx("edit_draft",actor=key,changes=doc,public=None)
        self.tx("confirm_draft",actor=key,draft_revision=k.state(self.db)["revision"],confirm=True,public=None)

    def tx(self,op,actor="pc",public=True,faces=(),**values):
        action=dict(op=op,**values)
        if actor is not None: action["actor"]=actor
        if public is not None: action["public"]=public
        rev=k.state(self.db)["revision"]
        return k.transact(self.db,dict(id=f"action-{rev}",expected_revision=rev,actions=[action]),Faces(faces))["outcomes"][0]

    def move(self,kind,loc,count=1,**kw):
        return self.tx("move_item",lot=ref(kind)["id"],count=count,location=loc,**kw)

    def begin(self,kind="recipe",key="a",quality="standard",batch=1,**kw):
        self.tx("learn_recipe",source="Synthetic instruction",recipe=ref(kind))
        return self.tx("start_project",project=key,recipe=ref(kind),station="fixture.equipment",batch=batch,quality=quality,**kw)

    def worker(self,who="pc"): return c.load(self.db,who)

    def finish(self,seconds,face=10):
        self.tx("work_project",project="a",seconds=seconds)
        return self.tx("finish_project",project="a",faces=[face])

    def test_review_catalogue_and_import_atomicity(self):
        path=ROOT/"review/Caldris-Equipment-Materials-v0.1.zip"
        self.assertEqual(eq.import_equipment(self.db,path),{"accepted":330})
        self.assertEqual(eq.import_equipment(self.db,path),{"accepted":330})
        self.assertIsNone(k.lookup(self.db,"armor.clothing")["data"]["min_str"])
        self.assertEqual(k.lookup(self.db,"weapon.dagger")["data"]["mass_g"],350)
        self.assertEqual(k.lookup(self.db,"material.iron")["data"]["profile"]["unit"],"kg")
        portable.validate(self.db)
        r=next(r for r in records() if r["id"]=="fixture.alchemy")
        r.update(id="bad");r["data"]["outputs"][0]["entry"]=ref("material")
        with self.assertRaises(ValueError): author.author_import(self.db,[r])
        self.assertFalse(self.db.execute("select 1 from content where id='bad'").fetchone())

    def test_nested_weight_volume_split_transfers_and_conservation(self):
        before=self.worker()["carried_g"]
        self.move("material","inside/fixture.equipment",8,new_lot="stored")
        self.assertEqual(self.worker()["carried_g"],before-800)
        with self.assertRaises(ValueError): self.move("material","inside/fixture.equipment",3,new_lot="overflow")
        with self.assertRaises(ValueError): self.move("equipment","inside/fixture.equipment")
        self.move("equipment","residence/fixture.place")
        with self.assertRaises(ValueError): self.move("shield","warehouse/unknown")
        self.make("npc")
        self.tx("transfer_item",lot="fixture.material",count=3,target="npc",new_lot="gift")
        self.assertEqual(eq.lot(self.worker("npc"),"gift")["count"],3)
        self.assertEqual(eq.lot(self.worker(),"fixture.material")["count"],4)
        with self.assertRaises(ValueError): self.tx("transfer_item",lot="fixture.material",count=1,target="npc",new_lot="gift")
        self.assertEqual(eq.lot(self.worker(),"fixture.material")["count"],4)

    def test_two_hands_wear_penalty_repair_and_broken_weapon(self):
        self.move("weapon","both")
        with self.assertRaises(ValueError): self.move("shield","left")
        for _ in range(3): self.tx("wear_item",lot="fixture.weapon",event="exposure",points=20)
        self.assertEqual(eq.weapon_bonus(self.db,eq.held(self.worker(),ref("weapon"))),(-1,0))
        self.begin("repair",vessel="fixture.weapon")
        self.finish(60)
        self.assertEqual(eq.item_info(self.db,eq.lot(self.worker(),"fixture.weapon"))["condition"],6500)
        self.tx("wear_item",lot="fixture.weapon",event="deliberate",points=100)
        with self.assertRaises(ValueError): eq.held(self.worker(),ref("weapon"))
        self.assertEqual(eq.item_info(self.db,eq.lot(self.worker(),"fixture.weapon"))["maximum"],10000)

    def test_work_failure_choices_and_material_limits(self):
        self.begin(quality="fine")
        self.assertEqual(eq.lot(self.worker(),"fixture.material")["count"],13)
        result=self.finish(60,8)
        self.assertEqual((result["status"],result["extension_percent"]),("choice",10))
        self.tx("resolve_project",project="a",choice="rework")
        with self.assertRaises(ValueError): self.tx("finish_project",project="a")
        self.finish(6,19)
        self.assertEqual(eq.lot(self.worker(),"output/a/0")["quality"],"fine")
        with self.assertRaises(ValueError): self.tx("finish_project",project="a")
        self.tx("start_project",project="b",recipe=ref("recipe"),station="fixture.equipment",quality="fine",batch=1)
        self.tx("work_project",project="b",seconds=60)
        self.tx("finish_project",project="b",faces=[4])
        self.tx("resolve_project",project="b",choice="lower",quality="standard")
        self.assertEqual(eq.lot(self.worker(),"output/b/0")["quality"],"standard")

    def test_alchemy_batch_roll_use_and_no_double_spending(self):
        self.assertEqual(self.begin("alchemy",batch=3)["required_seconds"],1980)
        self.assertEqual(eq.lot(self.worker(),"fixture.material")["count"],9)
        self.finish(1980)
        self.tx("spend_resource",public=None,pool="sp",amount=8,reason="test")
        res=self.tx("use_item",lot="output/a/0",faces=[4])
        self.assertEqual((res["pool"],res["restored"],res["rolls"][0]["faces"]),("sp",5,[4]))
        self.assertEqual(eq.lot(self.worker(),"output/a/0")["count"],2)
        with self.assertRaises(ValueError): self.tx("start_project",project="b",recipe=ref("alchemy"),station="fixture.equipment",quality="standard",batch=5)
        self.assertEqual(eq.lot(self.worker(),"fixture.material")["count"],9)

    def test_enchant_capacity_natural_spi_and_removal(self):
        before=c.sheet(self.db,"pc")
        self.begin("enchant",vessel="fixture.weapon")
        self.assertEqual(self.worker()["resources"]["mp"],before["resources"]["mp"]-2)
        self.finish(7200)
        self.assertEqual(c.sheet(self.db,"pc")["arcane_load"],0)
        self.move("weapon","both")
        view=c.sheet(self.db,"pc")
        self.assertEqual((view["effective"]["SPI"],view["arcane_load"],view["arcane_capacity"]),(2,2,before["arcane_capacity"]))
        self.tx("unbind_item",lot="fixture.weapon",binding=ref("enchantment"))
        self.assertEqual(c.sheet(self.db,"pc")["effective"]["SPI"],0)

    def test_exact_capacity_bands_and_encumbrance(self):
        f=lambda n:eq.load_band(n,4,(100,125,150,200),("stable","strained","unstable","overloaded","critical"))
        self.assertEqual(list(map(f,range(4,10))),["stable","strained","unstable","overloaded","overloaded","critical"])
        actor=self.worker()
        for grams,band in [(33750,"unencumbered"),(33751,"loaded"),(45001,"burdened"),(56251,"heavily burdened"),(67501,"immobile")]:
            actor["carried_g"]=grams
            self.assertEqual(c.derived(self.db,actor)["encumbrance"],band)

    def test_queue_interruption_restore_and_replay(self):
        self.begin();self.tx("queue_project",project="a",seconds=60)
        self.tx("schedule",actor=None,id="choice",due=20,notice="Review",decision=True)
        result=self.tx("advance",actor=None,public=None,seconds=60)
        self.assertEqual(result["seconds"],20)
        self.tx("answer",actor=None,public=None,id="choice",choice="continue")
        self.tx("pause_project",project="a")
        self.assertEqual(self.worker()["projects"]["a"]["worked"],20)
        self.tx("advance",actor=None,public=None,seconds=500)
        self.tx("queue_project",project="a",seconds=40)
        portable.export(self.db,self.root/"save.zip")
        portable.restore(self.root/"save.zip",self.root/"restored")
        other=k.connect(self.root/"restored/state.sqlite");self.addCleanup(other.close)
        rev=k.state(other)["revision"]
        command={"id":"finish-time","expected_revision":rev,"actions":[{"op":"advance","seconds":100}]}
        for db in (self.db,other):
            once=k.transact(db,command);self.assertEqual(k.transact(db,command),once)
            self.assertEqual(c.load(db,"pc")["projects"]["a"]["worked"],60)
        self.assertEqual(self.worker(),c.load(other,"pc"))
        self.tx("finish_project",project="a",faces=[10])
        self.assertEqual(eq.lot(self.worker(),"output/a/0")["count"],1)

    def test_rejects_invalid_inventory_at_checkpoint(self):
        actor=self.worker();actor["gear"][0]["location"]="inside/missing"
        self.db.execute("update actor set document=? where id='pc'",(k.encode(actor),))
        with self.assertRaises(ValueError): portable.export(self.db,self.root/"bad.zip")
        self.assertFalse((self.root/"bad.zip").exists())

    def test_intrinsic_weapon_exemption_critical_heavy_and_flat_damage(self):
        self.make("npc")
        pack=records()
        binding=next(r for r in pack if r["kind"]=="enchantment")
        binding["id"]="fixture.edge"
        binding["data"].update(wearer_load=0,binding=dict(scope="intrinsic",group="edge",damage_flat=2))
        pattern=next(r for r in pack if r["id"]=="fixture.enchant")
        pattern["id"]="fixture.bindedge";pattern["data"]["production"]["binding"]=ref("edge")
        author.author_import(self.db,[binding,pattern])
        self.begin("bindedge",vessel="fixture.weapon");self.finish(7200)
        self.move("weapon","both")
        self.assertEqual(c.sheet(self.db,"pc")["arcane_load"],0)
        w=k.lookup(self.db,"fixture.weapon");w["version"]=2;w["data"]["damage"]={"count":2,"sides":6};w["data"]["profile"]["revision"]=2
        author.author_import(self.db,[w])
        actor=self.worker();eq.lot(actor,"fixture.weapon")["entry"]["version"]=2
        encounter.save(self.db,"pc",actor)
        action=dict(target="npc",reason="Synthetic",weapon={"id":w["id"],"version":2},skill="Bladed Weapons",attribute="STR",
                    modifier=0,advantage=False,disadvantage=False,maneuver="heavy",harm=HARM)
        out=self.tx("attack",**action,faces=[20,1,1,1,1,1,1])
        self.assertEqual((out["damage"],len(out["rolls"][1]["faces"]),self.worker()["resources"]["sp"]),(8,6,10))

    def test_armor_handling_rank_once_and_condition_thresholds(self):
        f=ref("armor")
        armor=k.lookup(self.db,f["id"]);armor["version"]=2;armor["data"].update(dr=5,min_str=0,base_durability=100)
        author.author_import(self.db,[armor])
        for rank in range(7):
            actor=self.worker()
            actor["gear"].append(dict(entry=dict(id=f["id"],version=2),location="torso",count=1))
            actor["skills"]["Armor Handling"]=dict(allocated=0,earned_units=(0,25,75,175,375,775,1575)[rank]*3600)
            actor["carried_g"]=eq.mass(self.db,actor)
            self.assertEqual(eq.impaired_check(self.db,actor,{"skill":"Swimming"}),(min(rank,2)-2*(rank==6),rank<6))
            self.assertEqual(eq.movement(self.db,actor,10),10 if rank>=5 else 9 if rank>=3 else 8)
        line=eq.lot(self.worker(),"fixture.weapon")
        for points,band in [(7600,"excellent"),(7500,"worn"),(5100,"worn"),(5000,"damaged"),(2500,"severe"),(0,"broken")]:
            self.assertEqual(eq.item_info(self.db,{**line,"condition":points})["band"],band)

    def test_offhand_damage_negative_and_positive(self):
        for value in (-1,2):
            who="ac"+str(value);target="tg"+str(value)
            self.make(who);self.make(target)
            w=k.lookup(self.db,"fixture.weapon")
            w.update(id="fixture.light"+str(value));w["data"]["properties"]=["light"];w["data"]["profile"]["id"]=w["id"]
            author.author_import(self.db,[w])
            weapon=dict(id=w["id"],version=1)
            actor=self.worker(who);actor["modifiers"]["fixture"]={"STR":value}
            for hand in ("left","right"): actor["gear"].append(dict(lot=hand,location=hand,entry=weapon,count=1))
            actor["carried_g"]=eq.mass(self.db,actor);encounter.save(self.db,who,actor)
            self.tx("start_battle",actor=None,actors=[who,target],faces=[18,2])
            terms=dict(weapon=weapon,target=target,reason="fixture",skill="Bladed Weapons",attribute="STR",modifier=0,
                       advantage=False,disadvantage=False,harm=HARM)
            self.tx("attack",actor=who,**terms,faces=[15,3])
            out=self.tx("maneuver",actor=who,name="offhand",attacks=[{**terms,"weapon_lot":"right"}],faces=[15,3])
            self.assertEqual(out["attacks"][0]["damage"],3+min(0,value))
            self.tx("end_battle",actor=who,resolution="truce",reason="both stopped")

    def test_wearer_load_permitted_and_intrinsic_item_limit(self):
        actor=self.worker()
        for i in range(6):
            b=k.lookup(self.db,"fixture.enchantment")
            b.update(id=f"test.greater{i}")
            b["data"].update(tier=3,item_capacity=6,wearer_load=6,binding=dict(scope="wearer",attribute="SPI",bonus=1,group=f"group{i}"))
            author.author_import(self.db,[b])
            actor["gear"].append(dict(lot=f"band{i}",entry=ref("equipment"),location="wrists",count=1,enchants=[dict(id=b["id"],version=1)]))
        actor["carried_g"]=eq.mass(self.db,actor);encounter.save(self.db,"pc",actor)
        view=c.sheet(self.db,"pc")
        self.assertEqual((view["arcane_status"],view["arcane_capacity"],view["arcane_load"]),("critical",10,36))
        actor["gear"][-1]["enchants"].append(actor["gear"][-1]["enchants"][0])
        with self.assertRaises(ValueError): encounter.save(self.db,"pc",actor)

    def test_authored_range_ammunition_and_armor_on_normal_attack(self):
        self.make("npc")
        eq.import_equipment(self.db,ROOT/"review/Caldris-Equipment-Materials-v0.1.zip")
        bow={"id":"weapon.shortbow","version":1}
        data=c.record(self.db,bow,{"weapon"})
        ammo={"id":data["profile"]["ammunition_id"],"version":1}
        actor=self.worker()
        actor["gear"]+=[dict(entry=bow,location="both",count=1),dict(entry=ammo,location="pouch",count=2)]
        actor["carried_g"]=eq.mass(self.db,actor);encounter.save(self.db,"pc",actor)
        npc=self.worker("npc")
        npc["gear"].append(dict(entry=dict(id="armor.leather",version=1),count=1,location="torso"))
        npc["carried_g"]=eq.mass(self.db,npc);encounter.save(self.db,"npc",npc)
        terms=dict(target="npc",reason="fixture",weapon=bow,attribute="AGI",skill="Archery",modifier=0,advantage=False,disadvantage=False,
                   distance_m=5,harm={**HARM,"dr":0})
        with self.assertRaises(ValueError): self.tx("attack",**{**terms,"distance_m":200})
        self.assertEqual(eq.lot(self.worker(),ammo["id"])["count"],2)
        hit=self.tx("attack",**terms,faces=[16,5])
        self.assertEqual((hit["damage"],eq.lot(self.worker(),ammo["id"])["count"]),(3,1))
        self.tx("attack",**terms,faces=[1])
        with self.assertRaisesRegex(ValueError,"ammunition"): self.tx("attack",**terms)

    def test_severe_batch_loss_no_output_and_idempotent_debit(self):
        self.begin(quality="fine",batch=2)
        self.finish(120,1)
        actor=self.worker();self.assertEqual(actor["projects"]["a"]["status"],"failed")
        self.assertEqual(eq.lot(actor,"fixture.material")["count"],11)
        self.assertFalse(any(eq.identity(g).startswith("output/") for g in actor["gear"]))
        with self.assertRaises(ValueError): self.tx("finish_project",project="a")

    def test_npc_action_and_charge_conservation_across_lots(self):
        self.make("npc")
        f=k.lookup(self.db,"fixture.focus");f["version"]=2;f["data"].update(reservoir_mp=10,charge_seconds_per_mp=60)
        author.author_import(self.db,[f]);focus=dict(id=f["id"],version=2)
        actor=self.worker()
        for key in ("amber","jade"): actor["gear"].append(dict(entry=focus,lot=key,count=1))
        actor["carried_g"]=eq.mass(self.db,actor);encounter.save(self.db,"pc",actor)
        self.tx("charge_reservoir",focus=focus,lot="amber",amount=2,seconds=120)
        self.tx("charge_reservoir",focus=focus,lot="jade",amount=3,seconds=180)
        self.tx("transfer_item",lot="jade",new_lot="received",count=1,target="npc")
        self.assertEqual(self.worker()["charges"],{"amber":2})
        self.assertEqual(self.worker("npc")["charges"],{"received":3})
        self.assertEqual(self.worker()["resources"]["mp"],7)
        self.tx("move_item",actor="npc",lot="received",location="residence/fixture.place",count=1)
        with self.assertRaises(ValueError): encounter.reservoir_draws(self.worker("npc"),[dict(focus="received",limit=2)],2)

    def test_separate_volume_limit_and_spatial_nesting(self):
        actor=self.worker()
        g=eq.lot(actor,"fixture.equipment")
        actor["gear"].append({**g,"lot":"inner","location":"inside/fixture.equipment"})
        with self.assertRaisesRegex(ValueError,"nested spatial"): eq.mass(self.db,actor)
        actor["gear"].pop()
        g=eq.lot(actor,"fixture.material")
        stone=k.lookup(self.db,"fixture.material");stone["version"]=2;stone["data"].update(volume_ml=1001,mass_g=1)
        author.author_import(self.db,[stone])
        g.update(entry={"id":stone["id"],"version":2},location="inside/fixture.equipment",count=1)
        with self.assertRaisesRegex(ValueError,"volume exceeded"): eq.mass(self.db,actor)
