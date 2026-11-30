"""Items built from data/items.json. onUpdateProperties mirrors items/weapons/weapon.nut, armor/armor.nut,
helmets/helmet.nut, shields/shield.nut plus Reforged's hooks (weapon Reach, shield Reach ignore and fatigue-scaled
defense)."""
import math

from . import data


class Item:
    def __init__(self, key):
        self.key = key
        self.d = data.item(key)
        self.name = self.d.get("Name", key)
        self.stamina_modifier = self.d.get("StaminaModifier", 0)
        self.condition = float(self.d.get("Condition", 0))
        self.condition_max = float(self.d.get("ConditionMax", self.d.get("Condition", 0)))
        self.actor = None

    def on_update_properties(self, p):
        p.stamina += self.stamina_modifier


class Weapon(Item):
    def __init__(self, key):
        super().__init__(key)
        d = self.d
        self.damage_min = d.get("RegularDamage", 0)
        self.damage_max = d.get("RegularDamageMax", 0)
        self.armor_damage_mult = d.get("ArmorDamageMult", 1.0)
        self.direct_damage_mult = d.get("DirectDamageMult", 0.0)
        self.direct_damage_add = d.get("DirectDamageAdd", 0.0)
        self.head_chance = d.get("ChanceToHitHead", 0)
        self.shield_damage = d.get("ShieldDamage", 0)
        self.reach = d.get("Reach", 0)
        self.weapon_types = [t.lower() for t in d.get("weapon_types", [])]
        self.two_handed = d.get("two_handed", False)
        self.one_handed = "OneHanded" in d.get("flags", [])
        self.skill_specs = d.get("skills", [])

    @property
    def kind(self):
        return self.weapon_types[0] if self.weapon_types else None

    def on_update_properties(self, p):  # weapon.onUpdateProperties + Reforged Reach
        p.stamina += self.stamina_modifier
        p.damage_min += self.damage_min
        p.damage_max += self.damage_max
        p.damage_armor_mult *= self.armor_damage_mult
        p.direct_add += self.direct_damage_add
        p.head_hit_chance += self.head_chance
        p.reach += self.reach


class Armor(Item):
    """Body armor or helmet: Condition goes into Armor[part] (armor.onUpdateProperties / helmet.onUpdateProperties)."""
    def __init__(self, key, part):
        super().__init__(key)
        self.part = part

    def on_update_properties(self, p):
        p.stamina += self.stamina_modifier
        p.armor[self.part] += self.condition

    def take_damage(self, dmg):  # armor.onDamageReceived
        self.condition = max(0.0, self.condition - dmg)


class Shield(Item):
    def __init__(self, key):
        super().__init__(key)
        self.melee_defense = self.d.get("MeleeDefense", 0)
        self.reach_ignore = self.d.get("ReachIgnore", 2)
        self.skill_specs = self.d.get("skills", [])

    def defense_mult(self):  # Reforged shield.RF_getDefenseMult
        a = self.actor
        if a.has("effects.shieldwall"):
            return 1.0
        spec = "shields" in a.base_specialized()
        return 1.0 - (0.25 if spec else 0.5) * a.fatigue_pct()

    def get_melee_defense(self):  # Reforged shield.getMeleeDefense
        return math.floor(self.melee_defense * self.defense_mult())

    def on_update_properties(self, p):  # Reforged shield.onUpdateProperties
        if self.condition <= 0:
            return
        spec = "shields" in self.actor.base_specialized() or "shields" in p.specialized
        mult = 1.25 if spec else 1.0
        p.melee_defense += math.floor(self.get_melee_defense() * mult)
        p.stamina += self.stamina_modifier
        p.defensive_reach_ignore += self.reach_ignore

    def apply_shield_damage(self, dmg):  # shield.applyShieldDamage
        if self.condition <= 0:
            return
        if "shields" in self.actor.base_specialized():
            dmg = max(1, math.ceil(dmg * 0.5))
        self.condition = max(0.0, self.condition - dmg)
