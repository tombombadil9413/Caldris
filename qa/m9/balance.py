"""Legal character trajectories plus exact single-action distributions and a bounded sensitivity trial."""
from collections import Counter
from fractions import Fraction
from math import sqrt
from random import Random
from engine import characters as c, equipment, encounter
from fixture import Session, doc, DART, MEND, HARM, action
from test_m3 import Faces
from catalogue import write
from run import check

SWORD="weapon.longsword"
DAGGER="weapon.dagger"
BOW="weapon.shortbow"
ARMOR="armor.leather"
ARROW="item.arrow"
PROFILES=[
 ("warrior","STR VIT AGI","Bladed Weapons",SWORD,True),
 ("duelist","AGI STR VIT","Bladed Weapons",DAGGER,False),
 ("assassin","AGI INT STR","Stealth",DAGGER,True),
 ("archer","AGI VIT INT","Archery",BOW,False),
 ("archmage","INT SPI VIT","Spellcraft",None,False),
 ("battle_mage","STR INT SPI","Bladed Weapons",SWORD,True),
 ("healer","SPI INT VIT","Medicine",None,False),
 ("artifact","INT SPI CHA","Enchanting",None,False),
 ("craft","STR INT VIT","Smithing",None,False),
 ("merchant","CHA INT AGI","Commerce",None,False),
 ("leader","CHA VIT SPI","Leadership",SWORD,False),
 ("generalist","INT AGI CHA","Lore",DAGGER,False),
 ("extreme","INT SPI AGI","Unarmed",None,False)]
LEVELS=(1,4,10,20,30)


def distribution(bonus,die,flat,dc,dr=0,auto=False):
    # Exact weights out of 20 * die**2. A natural 20 doubles dice only on a hit.
    freq=Counter()
    for f in range(1,21):
        if not auto and f+bonus<dc:
            freq[0]+=die**2
        elif f==20 and not auto:
            for x in range(1,die+1):
                for y in range(1,die+1):
                    freq[max(0,x+y+flat-dr)]+=1
        else:
            for x in range(1,die+1):
                freq[max(0,x+flat-dr)]+=die
    check(freq.total()==20*die**2,"probability mass")
    return freq


def mean(freq):
    return Fraction(sum(k*n for k,n in freq.items()),freq.total())


def trial(seed,n,freq):
    # Same uniforms across rows. Isolated 24 HP threshold, no opponent turns.
    bag=sorted(freq.elements())
    rng=Random(seed)
    count=sum(sum(bag[int(rng.random()*len(bag))] for _ in range(4))>=24 for _ in range(n))
    z=1.959964
    p=count/n
    center=(p+z*z/(2*n))/(1+z*z/n)
    half=z*sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return [count,round(max(0,center-half),5),round(min(1,center+half),5)]


def capture(s,who,name,level,skill,weapon,kindled):
    a=s.person(who)
    v=c.derived(s.db,a)
    stats=v["effective"]
    check(v["level"]==level and v["attribute_points"]==0 and
          v["maxima"]["hp"]==24+4*stats["VIT"] and v["maxima"]["sp"]==12+3*stats["VIT"] and
          v["maxima"]["mp"]==(12+4*stats["SPI"] if kindled else None),"derived sheet")
    def rank(key):
        return encounter.rank(a,key)
    key,skill_used,die={None:("STR","Unarmed",4),SWORD:("STR","Bladed Weapons",8),
                        DAGGER:("AGI","Bladed Weapons",4),BOW:("AGI","Archery",6)}[weapon]
    if weapon is None and stats["AGI"]>stats["STR"]:
        key="AGI"
    if weapon:
        equipment.held(a,dict(id=weapon,version=1))
    bonus=stats[key]+rank(skill_used)
    flat=0 if weapon==BOW else stats[key]
    freq=distribution(bonus,die,flat,13)
    dr=equipment.primary_armor(s.db,a)[1]
    attr=next(k for k,names in {
        "STR":["Bladed Weapons","Unarmed"], "AGI":["Archery","Stealth"],
        "INT":["Medicine","Spellcraft","Enchanting","Smithing","Lore"],
        "CHA":["Commerce","Leadership"]}.items() if skill in names)
    row=dict(profile=name,aptitude=a["aptitude"],level=level,**stats,**v["maxima"],
             defense=v["physical_defense"],resistance=v["magical_resistance"],capacity=v["arcane_capacity"],
             primary=skill,check_stat=attr,rank=rank(skill),primary_dc15=str(Fraction(sum(f+stats[attr]+rank(skill)>=15 for f in range(1,21)),20)),
             weapon=weapon or "unarmed",armor_dr=dr,weapon_rank=rank(skill_used),
             attack_mean=str(mean(freq)),vs_dr2=str(mean(distribution(bonus,die,flat,13,2))),
             incoming_mean=str(mean(distribution(4,8,2,v["physical_defense"],dr))),
             arcane_rank=None,dart_mp=None,dart_mean=None,dart_per_mp=None,dart_casts=None,mend_mp=None,
             mend_ceiling_mean=None,mend_per_mp=None)
    if kindled:
        for spell in [DART,MEND]:
            entry=c.record(s.db,spell,{"spell"})
            q=encounter.cast_quote(s.db,dict(actor=who,spell=spell,distance_m=0,requirements=entry["program"]["requirements"]))
            affinity=entry["currents"][0] in a["affinities"]
            check(q["price_mp"]==2-affinity and q["control_dc"] is None and
                  q["effect"]["spi"] is True and (q["effect"]["count"],q["effect"]["sides"],q["effect"]["flat"])==(1,8,0),
                  "Learned quote changed")
            mp=q["price_mp"]
            if spell==DART:
                dart=mean(distribution(stats["INT"]+rank("Arcane")+2*affinity,8,stats["SPI"],13))
                row.update(arcane_rank=rank("Arcane"),dart_mp=mp,dart_mean=str(dart),dart_per_mp=str(dart/mp),
                           dart_casts=v["maxima"]["mp"]//mp)
            else:
                mend=mean(distribution(0,8,stats["SPI"],0,auto=True))
                row.update(mend_mp=mp,mend_ceiling_mean=str(mend),mend_per_mp=str(mend/mp))
    n=100*s.lab.args.size
    count,lo,hi=trial(s.lab.seed,n,freq)
    return dict(row,physical_24_in_four=count,samples=n,low95=lo,high95=hi)


def run(lab):
    rows=[]
    s=Session(lab,"builds",actors=False,events=False,gear=[SWORD,DAGGER,BOW,ARROW,ARMOR])
    for name,order,skill,weapon,armored in PROFILES:
        for aptitude in ("Kindled","Unkindled"):
            who=name+aptitude[0]
            kindled=aptitude=="Kindled"
            priority=order.split()
            stats=dict.fromkeys(c.ATTRIBUTES,0)
            stats[priority[0]]=stats[priority[1]]=1
            if name=="extreme":
                stats.update(INT=3,SPI=3,VIT=-2,CHA=-2)
            gear=[dict(entry=dict(id=k,version=1),count=10 if k==ARROW else 1) for k in
                  [weapon,ARMOR if armored else None,ARROW if weapon==BOW else None] if k]
            ranks={skill:3}
            if kindled:
                ranks["Arcane"]=1 if name in ("archmage","battle_mage","artifact","extreme") else 0
            affinities=["Radiance" if name=="healer" else "Arcane"] if kindled else []
            s.create(who,doc(stats=stats,skill_ranks=ranks,gear=gear,perks=[],aptitude=aptitude,
                             affinities=affinities,spells=[DART,MEND] if kindled else []))
            if weapon:
                s.turn(dict(op="move_item",public=True,actor=who,lot=weapon,location="both" if weapon==BOW else "right",count=1))
            if armored:
                s.turn(dict(op="move_item",public=True,actor=who,lot=ARMOR,location="torso",count=1))
            last=1
            for level,hours in zip(LEVELS,[0,100,175,200,400]):
                if level>1:
                    xp=250*level*(level-1)-s.person(who)["xp"]
                    batch=[dict(op="award_xp",actor=who,amount=xp,source=who+str(level),reason="synthetic benchmark")]
                    plan=Counter()
                    for i in range(level-last):
                        k=next(k for k in priority+list(c.ATTRIBUTES) if stats[k]<7)
                        stats[k]+=1
                        plan[k]+=1
                    batch.extend(dict(op="raise_attribute",actor=who,attribute=k,points=n) for k,n in plan.items())
                    school="Arcane" if kindled and name in ("archmage","battle_mage","artifact","extreme") else skill
                    batch.append(dict(op="train",actor=who,skill=school,seconds=hours*3600,method="practice",
                                      reason="controlled practice",source="training-"+who+str(level)))
                    s.turn(*batch)
                rows.append(capture(s,who,name,level,skill,weapon,kindled))
                last=level
    # End-point native controls after recording the independent trajectories.
    s.rng=Faces([17,5])
    arrow=action("attack",actor="archerK",target="warriorU",skill="Archery",attribute="AGI",
                 weapon=dict(id=BOW,version=1),distance_m=20,modifier=0,advantage=False,
                 disadvantage=False,harm=HARM,reason="legal bow control")
    hit=s.turn(arrow)
    check(hit["damage"]==3 and equipment.lot(s.person("archerK"),ARROW)["count"]==9,
          "bow damage, DR or ammunition")
    s.rng=Faces([18,4])
    dart=s.turn(dict(s.cast(DART,target="merchantU",harm=HARM),actor="archmageK"))
    check(dart["damage"]==11 and dart["payment"]["mp"]==1,"Dart control")
    s.rng=Faces([4])
    before=s.person("merchantU")["resources"]["hp"]
    heal=s.turn(dict(s.cast(MEND,target="merchantU"),actor="healerK"))
    check(s.person("merchantU")["resources"]["hp"]==before+11 and heal["payment"]["mp"]==1,"Mend control")
    s.close()
    check(len(rows)==130,"matrix coverage")
    write(lab,"matrix.csv",rows)
    lab.emit("builds","legal native trajectories, price checks and exact PMFs",rows=len(rows),
             trials_per_row=lab.args.size*100,seed_used=lab.seed)
    lab.emit("authored builds","specific perk, creature, artifact and control interactions","blocked",
             reason="incomplete executable families, no substitution for missing entries")
