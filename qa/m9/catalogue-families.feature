Feature: Preserve the pinned catalogue terms when adding a shared M8 handler
  # Interface acceptance cases for mappings still staged at 78a2def.
  # SPI is zero unless specified. Set ordinary environmental modifiers to zero.
  # Run each scenario on a disposable save for player and NPC actors.

  Scenario Outline: A self-targeted sense has its own radius and disclosure rules
    Given an eligible caster and privately recorded candidate sources at R and R+1 metres
    When <spell> runs at base radius <base> or with its range mastery at <extended>
    Then only eligible sources at or within the selected R can contribute
    And the separate information mastery can reveal <extra> only under <condition>
    And expiration or broken concentration removes access to future observations
    Examples:
      | spell               | base | extended | extra                     | condition                               |
      | arcane.detect_magic | 10   | 20       | broad current             | accessible active signature             |
      | flame.heat_sense    | 10   | 15       | moving or stationary heat | no intervening solid barrier            |
      | frost.cold_trace    | 10   | 15       | standing or flowing water | unblocked and outside a living creature |
      | stone.stone_sense   | 5    | 10       | broad material class      | caster touches ground                   |

  Scenario Outline: Section damage and lifetime retain their authored semantics
    Given two undamaged sections of <spell> with valid substrate <substrate> and SPI zero
    When one section receives 7 eligible structural damage with no penetration
    Then that section has <remaining> HP and its neighbour still has <initial> HP
    And restoring and retrying the same request preserves both values
    And after 10 minutes at base duration the expected state is <end>
    Examples:
      | spell                  | substrate          | initial | remaining | end                     |
      | arcane.force_barrier   | none required      | 20      | 16        | barrier expires         |
      | stone.stone_wall       | existing earth     | 20      | 16        | physical wall remains   |
      | frost.ice_bastion      | available water    | 15      | 10        | barrier expires         |
      | hybrid.glacial_bastion | water and minerals | 22      | 18        | barrier expires         |

  Scenario Outline: Repeated exposure accounts for the authored first hit
    Given SPI +3, no mitigation, and independent successful damage dice totalling 6 for each hit
    When A then B are hit in round one and only A is exposed in round two
    Then the combined raw damage sequence for <spell> is <damage>
    And replaying the second exposure after restore repeats neither damage nor cost
    And two callbacks in the same round cannot hit the same target twice
    Examples:
      | spell                    | damage  |
      | flame.firestorm          | 9, 9, 6 |
      | hybrid.fire_vortex       | 9, 6, 6 |
      | hybrid.crown_of_tempests | 9, 6, 6 |
    # For Crown, assert exact equal fire/lightning components before mitigation,
    # including 9/2 each on the first hit. One HP settlement per D08.

  Scenario Outline: A passive skill modifier is scoped to the action
    Given a character who meets all prerequisites and has purchased <perk>
    When identical eligible and ineligible checks use the same fixed roll
    Then <eligible> gains +2 and <excluded> gains zero from this perk
    And after confirmed removal and restore both checks gain zero from this perk
    Examples:
      | perk                   | eligible                    | excluded                          |
      | perk.agi.light_fingers | discreet Sleight of Hand    | open display of manual dexterity  |
      | perk.agi.silent_step   | move quietly using Stealth  | conceal visible tracks            |
      | perk.cha.stagecraft    | Performance for an audience | private rehearsal with no audience |

  Scenario Outline: The workshop is a dependency of a pinned plan
    Given a learned mapped <plan> and exact materials for two batches in inventory
    When the worker requests that plan at an unavailable or wrong facility
    Then the action refuses without a debit or a new work order
    When the same worker starts the plan at the exact authored facility
    Then completed production consumes the pinned inputs and packaging exactly twice
    And the output lot, time and skill derive from the pinned plan
    Examples:
      | plan                               |
      | every supported manufacturing plan |
      | every standard alchemical formula  |

  Scenario Outline: Overlapping doses project the strongest active value
    Given <strong> is active on a character
    When the same character finishes applying <weak> before the stronger dose expires
    Then the active <channel> bonus remains <bonus>
    And save, restore and retry preserve the value and both original expiry times
    And when just one dose remains its authored bonus applies
    Examples:
      | strong     | weak      | channel         | bonus |
      | stone_guard| stone_skin| physical DR     | 2     |
      | storm_dash | windstride| ordinary stride | 5     |
