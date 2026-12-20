Feature: Incoming shared M8 mechanics meet the approved contract
  # Rule-level cases at d75e644. Bind these to native actions when those actions exist.
  # A blocked contract receives no execution credit.

  Scenario Outline: Workshop access and exact work settlement
    Given a pinned plan, an eligible worker and exact stock for two items
    And a fixed workshop of the plan's facility type with grade <grade>, batch limit <limit> and access <access>
    When the worker requests a batch of two while <presence>
    Then the engine <start>
    And a refusal changes neither inventory, reservations, clock nor workshop occupancy
    Examples:
      | grade       | limit | access              | presence       | start                          |
      | established | 2     | rented and valid    | present        | accepts and applies grade +1   |
      | improvised  | 2     | shared and valid    | present        | accepts and applies grade -2   |
      | basic       | 1     | owned and valid     | present        | refuses capacity               |
      | basic       | 2     | permission withheld | present        | refuses access                 |
      | basic       | 2     | owned and valid     | already en route | refuses effective absence    |

  Scenario: Workshop interruption and restoration preserve obligations
    Given a project has begun at an authorized workshop with the pinned inputs reserved or debited as the contract requires
    When the worker loses access or leaves before completing eligible work
    Then completion refuses and remaining work follows D11
    And there is no new rental, duplicate debit, refund or output without an applicable rule
    When eligible access returns and the worker finishes the outstanding work
    Then inventory reflects exactly the completed batch, including packaging and any approved energy cost
    And trusted restore and exact retry preserve the same lot and settlement
    # Portable station tests and plan-oracle tests are controls. Fixed access and concurrent sharing await the native contract.

  Scenario Outline: Scoped source-backed modifiers preserve eligibility
    Given an otherwise identical character before and after gaining <entry>
    When resolving <eligible> and <excluded> with the same fixed dice
    Then the source adds +2 only to the eligible check
    Examples:
      | entry                    | eligible                           | excluded                         |
      | perk.agi.light_fingers   | discreet Sleight of Hand           | open manual dexterity            |
      | ancestry.beastkin scent  | scent-based tracking               | hearing-based detection          |
      | enchant.duskweave        | visual Stealth in dim light        | visual Stealth in open bright light |
      | enchant.quiet_sole       | quiet footsteps on ordinary surfaces | concealing speech              |

  Scenario: Stacking, respec and derived-resource effects survive restore
    Given a sourced timed enhancement, a weaker identical enhancement, and an unlike scoped effect
    When the weaker source is applied and the stronger expires
    Then only the strongest eligible value counts at each instant and the unlike effect keeps its own scope
    When a confirmed D13 removal invalidates prerequisites
    Then dependent perks refund their points without extra removal charges and all affected maxima recompute
    And a falling maximum clamps current values, a rising maximum does not refill them
    And restore and exact retry preserve the remaining sources and resources

  Scenario: A sensory query reveals only accessible information
    Given Detect Magic at SPI zero and active signatures at 10 and 11 metres, with a separate hidden signature behind a substantial barrier
    When the base spell queries the local scene
    Then only the accessible signature at 10 metres is detected
    When the appropriate mastery expands the radius or permits a broad-current disclosure
    Then only the authored extra range or information becomes available
    And the player projection, text and serialized payload omit hidden lore and undisclosed signatures

  Scenario: Counterspell validates both sides and settles each action once
    Given a legal known cast and an eligible counterspeller with valid awareness, timing, range, reaction and MP
    When the counter wins the actual opposed rolls under R-M8-06(a)
    Then both pay the quoted cost, the original action and reaction are each used once, and no target rolls occur
    And exact retry after restore replays that receipt
    Given an invalid predeclared reaction in the same setup
    Then the complete request refuses before any dice or debit

  Scenario Outline: Dispel range of authority and retry entitlement
    Given a persistent tier <tier> effect with an original opposition basis and no source exception
    When a dispeller makes a legal attempt with <spell>
    Then eligibility is <eligible>
    And a legal failed attempt pays once and only a recorded material change can permit another attempt by that dispeller
    And a legacy effect without pinned basis is refused, even after the original caster advances
    Examples:
      | tier | spell          | eligible |
      | III  | Dispel         | yes      |
      | IV   | Dispel         | no       |
      | V    | Greater Dispel | yes      |
    # Suppression, where authored, must expire without re-creating the effect or changing original opposition terms.
    # Artifact and permanent physical change controls remain protected; exact retry never resets entitlement.

  Scenario: An authored ritual changes bounded object state once
    Given an authored ritual with exact time, materials and admissible object target
    When work is interrupted before the approved completion point
    Then expenditure and resumption follow the source and only elapsed eligible work counts
    When the ritual completes
    Then stable object ID, material, location, character access, state, provenance and expiry follow R-M8-03
    And only authored sections have HP and DR, and unrelated objects remain untouched
    And exact retry and restore do not duplicate a creation, destruction, payment or expiry callback

  Scenario Outline: A creature moves only in an available native mode
    Given <creature> with an authored <mode> and speed in a feasible medium
    When it moves using that mode up to the authored speed
    Then the engine accepts the request and refuses one metre over the cap
    And an unsupported medium or mode may not borrow that speed
    And hampered voluntary movement is half pace and restraint prohibits voluntary movement
    Examples:
      | creature            | mode   |
      | creature.eagle      | flight |
      | creature.crocodile  | swim   |
    # Supply source-backed mode/speed and geometry. If a source lacks an independent mode speed, block that case.

  Scenario: Conditional Shade resistance is neither presumed on nor forced off
    Given a Shade elemental without an established incorporeal state
    Then the conditional mundane resistance cannot be inferred
    Given a source-authorized established incorporeal state and otherwise identical incoming damage
    Then the conditional trait follows its written eligibility and state transitions
    And no toggle, transition duration or default is inferred where the catalogue supplies none
