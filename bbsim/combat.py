"""Attack resolution and damage.

attack()          skills/skill.nut attackEntity + onScheduledTargetHit, as modularized by Modular Vanilla
                  (MV_getHitchance, MV_getDamageRegular/Armor/Direct).
receive_damage()  entity/tactical/actor.nut onDamageReceived as modularized by MV (MV_calcArmorDamageReceived,
                  MV_calcHitpointsDamageReceived), injuries (Reforged MV_selectInjury), morale on hit.
check_morale()    actor.checkMorale (MV modularized; Reforged positive/negative bravery).
"""
import math

from .const import (ARMOR_DIRECT_MITIGATION, BODY, FATIGUE_ON_MISS, FATIGUE_PER_HIT, FLEEING, HEAD,
                    HEAD_INJURY_MULT, HIT_CHANCE_MAX, HIT_CHANCE_MIN, INJURY_MIN_DAMAGE, MORALE_NAMES,
                    MORALE_ON_HIT_BASE, MORALE_ON_HIT_MIN, OPPONENT_ADJ_MULT, ALLY_ADJ_MULT, sq_round)


class Hit:
    """Const.Tactical.HitInfo"""
    def __init__(self, dmg_regular, dmg_armor, direct, fatigue, part, body_mult, inj_mult, injuries, free=False):
        self.dmg_regular = dmg_regular
        self.dmg_armor = dmg_armor
        self.direct = direct
        self.fatigue = fatigue
        self.part = part
        self.body_mult = body_mult
        self.inj_mult = inj_mult
        self.injuries = injuries
        self.free = free
        self.damage_minimum = 0
        self.dmg_hp = 0              # DamageInflictedHitpoints
        self.dmg_armor_done = 0.0    # DamageInflictedArmor
        self.notes = []


def ALWAYS_HIT_ON():
    from . import const
    return const.ALWAYS_HIT


def hit_chance(att, target, skill, pu=None, pd=None):  # MV_getHitchance (melee, same level)
    pu = pu or att.props_for_use(skill, target)
    pd = pd or target.props_for_defense(att, skill)
    ms = pu.melee_skill * pu.melee_skill_mult
    d = target.defense(att, skill, pd)
    if not skill.uses_hitchance:
        return 100, ms, d
    return max(HIT_CHANCE_MIN, min(HIT_CHANCE_MAX, ms - d)), ms, d


def attack(att, target, skill, free=False):
    fight = att.fight
    rng = fight.rng
    pu = att.props_for_use(skill, target)
    pd = target.props_for_defense(att, skill)
    chance, ms, d = hit_chance(att, target, skill, pu, pd)
    if ALWAYS_HIT_ON():
        chance = 100                                  # what-if: every attack connects
    r = rng.randint(1, 100)
    tag = getattr(pu, "_log_tag", "")
    reach_note = getattr(pu, "_reach_bonus", 0)
    rb = f" reach {reach_note:+d}" if reach_note else ""
    att.bump("attacks")
    if free:
        att.bump("free_attacks")
    if r > chance:
        if not target.has("perk.shield_expert"):   # Reforged Shield Expert restores the Fatigue
            target.change_fatigue(FATIGUE_ON_MISS * target.p.fatigue_effect_mult)   # actor.onMissed
        target.emit("on_missed", att, skill)
        att.emit("on_target_missed", skill, target)
        fight.log(f"    {att.name} {skill.name}{tag} -> {target.name}: MISS {chance:.0f}% (roll {r}) [MS {ms:.0f} vs MD {d}{rb}]")
        return False
    att.bump("hits")
    part = HEAD if rng.randint(1, 100) <= pu.head_hit_chance else BODY
    mult = pu.damage_total_mult * pu.melee_damage_mult
    r1 = rng.randint(pu.damage_min, pu.damage_max)
    r2 = rng.randint(pu.damage_min, pu.damage_max)
    hit = Hit(dmg_regular=r1 * pu.damage_regular_mult * mult,
              dmg_armor=r2 * pu.damage_armor_mult * mult,
              direct=min(1.0, pu.direct_mult * (skill.direct_damage + pu.direct_add + pu.direct_melee_add)),
              fatigue=FATIGUE_PER_HIT * pu.fatigue_dealt_mult,
              part=part,
              body_mult=pu.head_damage_mult if part == HEAD else pu.body_damage_mult,
              inj_mult=pu.threshold_to_inflict_injury_mult,
              injuries=skill.injuries, free=free)
    hit.damage_minimum = pu.damage_minimum
    hit.notes.extend(getattr(pu, "_notes", []))
    if part == HEAD and pu.head_hit_chance != 25:
        hit.notes.append(f"head chance {pu.head_hit_chance}%")
    att.emit("on_before_target_hit", skill, target, hit)
    fight.log(f"    {att.name} {skill.name}{tag} -> {target.name}: HIT {chance:.0f}% (roll {r}) [MS {ms:.0f} vs MD {d}{rb}] "
              f"{part.upper()}: rolls {r1}/{r2}")
    receive_damage(target, att, skill, hit)
    if part == HEAD:
        att.bump("head_hits")
    it = target.armor_item(part)   # full armor break (NWM definition), counted for every weapon
    if hit.dmg_armor_done > 0 and it is not None and it.condition <= 0 and it.condition_max >= 150:
        att.bump("breaks")
    att.bump("dmg_hp", hit.dmg_hp)
    att.bump("dmg_armor", hit.dmg_armor_done)
    att.stats.setdefault("hit_log", []).append((hit.dmg_hp, hit.dmg_armor_done, part, free))
    if att.is_alive():
        att.emit("on_target_hit", skill, target, part, hit.dmg_hp, hit.dmg_armor_done)
    return True


def receive_damage(target, att, skill, hit):
    fight = target.fight
    ph = target.props_for_being_hit(att, skill, hit)
    mult = ph.dmg_recv_total * ph.dmg_recv_melee
    da = hit.dmg_armor * ph.dmg_recv_armor * mult
    dr = hit.dmg_regular * ph.dmg_recv_regular * mult
    piece = target.armor_item(hit.part)
    before = target.armor(hit.part)
    rem, armor_dmg = 0.0, 0.0
    if hit.direct < 1.0:                                          # MV_calcArmorDamageReceived
        rem = ph.armor[hit.part]
        armor_dmg = min(rem, da)
        rem -= armor_dmg
    hp = max(0.0, dr * hit.direct * ph.dmg_recv_direct - rem * ARMOR_DIRECT_MITIGATION)   # MV_calcHitpointsDamageReceived
    if rem <= 0 or hit.direct >= 1.0:
        hp += max(0.0, dr * max(0.0, 1.0 - hit.direct * ph.dmg_recv_direct) - armor_dmg)
    hp = max(0, max(sq_round(hp * hit.body_mult),                  # MV: DamageMinimum
                    min(sq_round(hit.damage_minimum), sq_round(hit.damage_minimum * ph.dmg_recv_total))))
    hit.dmg_hp, hit.dmg_armor_done = hp, armor_dmg
    target.change_fatigue(hit.fatigue * ph.fatigue_effect_mult)   # MV_calcFatigueDamageReceived
    hp_before = target.hp
    target.hp -= hp
    if hit.direct < 1.0:
        target.take_armor_damage(hit.part, da)
    mods = list(hit.notes)
    if ph.dmg_recv_total < 1:
        mods.append(f"damage taken x{ph.dmg_recv_total:.2f}")
    if ph.dmg_recv_armor < 1:
        mods.append(f"armor damage taken x{ph.dmg_recv_armor:.2f}")
    if ph.dmg_recv_direct > 1:
        mods.append(f"armor-ignoring x{ph.dmg_recv_direct:.1f}")
    fat = sq_round(hit.fatigue)
    fight.log(f"      {piece.name if piece else hit.part + ' armor'} {before:.0f} -> {target.armor(hit.part):.0f} "
              f"(-{armor_dmg:.0f}), HP {hp_before} -> {max(0, target.hp)} (-{hp})"
              f"{'  +' + str(fat) + ' Fatigue' if fat != FATIGUE_PER_HIT else ''}"
              f"{'  (' + ', '.join(mods) + ')' if mods else ''}")
    if target.hp <= 0:
        fight.log(f"      {target.name} is KILLED")
        return
    if hp >= INJURY_MIN_DAMAGE and hit.injuries and ph.affected_by_injuries and ph.threshold_to_receive_injury_mult != 0:
        apply_injury(target, hp, hit, hit.injuries[1] if hit.part == HEAD else hit.injuries[0])
    if hp >= MORALE_ON_HIT_MIN:                                    # MV_checkMoraleOnDamageReceived
        threat = att.p.threat_on_hit if att is not None and att is not target else 0
        check_morale(target, -1, MORALE_ON_HIT_BASE * (1.0 - target.hp / target.hp_max()) - threat, f"lost {hp} HP")


def apply_injury(target, dmg, hit, table):  # Reforged actor.MV_selectInjury (weighted by how far each is exceeded)
    from .library.injuries import Injury
    p = target.p
    mult = hit.inj_mult * p.threshold_to_receive_injury_mult * (HEAD_INJURY_MULT if hit.part == HEAD else 1.0)
    frac = dmg / target.hp_max()
    cands = [(n, t * mult) for n, t in table if t * mult <= frac and not target.has("injury." + n)]
    if not cands:
        return
    weights = [math.pow(t / frac, 4 * frac) for _, t in cands]
    name = target.fight.rng.choices([n for n, _ in cands], weights)[0]
    target.add_skill(Injury(name))
    target.stats.setdefault("injuries", []).append(name)
    target.fight.log(f"      INJURY: {target.name} suffers {name}")


def check_morale(a, change, difficulty, why):  # actor.checkMorale (negative change; MV modularized)
    if a.morale == FLEEING or change >= 0 or getattr(a, "ignore_morale", False):   # MoraleState.Ignore
        return
    p = a.p
    threat = 0
    support = 0
    for o in a.fight.adjacent(a):
        if o.is_fleeing():
            continue
        if o.faction != a.faction:
            threat += OPPONENT_ADJ_MULT + o.p.threat
        else:
            support += ALLY_ADJ_MULT
    chance = min(95, p.get_bravery() + difficulty * 1.0 - threat + support)
    r = a.fight.rng.randint(1, 100)
    if r <= chance:
        a.fight.log(f"      morale check ({why}): {chance:.0f}% (roll {r}) -> holds, {MORALE_NAMES[a.morale]}")
        return
    a.morale -= 1
    a.bump("morale_drops")
    if a.morale == FLEEING:
        a.remove_by_id("effects.shieldwall")       # actor.setMoraleState(Fleeing)
    a.fight.log(f"      morale check ({why}): {chance:.0f}% (roll {r}) -> FAILS, now {MORALE_NAMES[a.morale]}")
