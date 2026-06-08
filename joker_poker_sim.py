import random
from collections import Counter
from itertools import combinations

# Card ranks and suits
RANKS = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
SUITS = ['♠', '♥', '♦', '♣']
RANK_VALUE = {r: i for i, r in enumerate(RANKS, 2)}  # 2=2, ..., A=14

JOKER = ('JOKER', '')

def full_deck():
    deck = [(r, s) for r in RANKS for s in SUITS]
    deck.append(JOKER)
    return deck

def hand_rank(hand):
    """
    Evaluate a 5-card hand with joker wild.
    Returns a tuple for comparison (higher = better).
    Hand rank order: high card, pair, two pair, trips, straight, flush,
                     full house, four of a kind, straight flush, five of a kind
    """
    joker_count = sum(1 for c in hand if c == JOKER)
    normal = [c for c in hand if c != JOKER]

    ranks = sorted([RANK_VALUE[c[0]] for c in normal], reverse=True)
    suits = [c[1] for c in normal]

    rank_counts = Counter(ranks)
    counts = sorted(rank_counts.values(), reverse=True)
    unique_suits = set(suits)

    # Check for flush potential (all same suit, joker adapts)
    is_flush = len(unique_suits) == 1 and joker_count == 0 or \
               len(unique_suits) == 1 and joker_count > 0 or \
               (joker_count > 0 and len(unique_suits) <= 1)
    # More precise flush check: all non-joker cards same suit
    is_flush = (len(unique_suits) == 1) if normal else joker_count > 0

    # Check for straight (joker fills gaps)
    def is_straight_check(ranks_list, wilds):
        if not ranks_list:
            return True, 14
        unique_r = sorted(set(ranks_list), reverse=True)
        # Try all possible positions for wilds
        # Check if we can form 5 consecutive ranks
        # with the given normal ranks + wilds
        all_ranks = list(range(2, 15))
        # Also check A-2-3-4-5 (wheel)
        extended = ranks_list[:]

        for high in range(14, 5, -1):
            needed = set(range(high - 4, high + 1))
            have = set(ranks_list)
            missing = needed - have
            # Check no duplicates needed
            covered = Counter(ranks_list)
            duplicates = sum(v - 1 for v in covered.values())
            if len(missing) <= wilds and duplicates == 0:
                return True, high
        # Check wheel: A-2-3-4-5
        needed = {14, 2, 3, 4, 5}
        have = set(ranks_list)
        missing = needed - have
        covered = Counter(ranks_list)
        duplicates = sum(v - 1 for v in covered.values())
        if len(missing) <= wilds and duplicates == 0:
            return True, 5  # high card is 5
        return False, 0

    straight_ok, straight_high = is_straight_check(ranks, joker_count)

    # Build effective hand considering joker
    total_cards = 5
    effective_counts = counts[:]
    remaining_wilds = joker_count

    # Best use of jokers for hand rank
    # Five of a kind
    if joker_count > 0 and counts and counts[0] + joker_count >= 5:
        five_rank = max(rank_counts, key=lambda r: (rank_counts[r], r))
        return (9, [five_rank] * 5)

    # Straight flush
    if straight_ok and is_flush:
        return (8, [straight_high])

    # Four of a kind (with joker)
    if joker_count > 0:
        if counts and counts[0] + joker_count >= 4:
            top = max(rank_counts, key=lambda r: (rank_counts[r], r))
            kickers = sorted([r for r in ranks if r != top], reverse=True)
            return (7, [top, top, top, top] + kickers[:1])
    else:
        if counts[0] == 4:
            top = max(r for r, c in rank_counts.items() if c == 4)
            kicker = max(r for r, c in rank_counts.items() if c != 4)
            return (7, [top, top, top, top, kicker])

    # Full house
    if joker_count == 0 and counts[0] == 3 and counts[1] == 2:
        three = max(r for r, c in rank_counts.items() if c == 3)
        two = max(r for r, c in rank_counts.items() if c == 2)
        return (6, [three, three, three, two, two])
    if joker_count == 1 and counts[0] == 2 and len(counts) >= 2 and counts[1] == 2:
        pairs = sorted([r for r, c in rank_counts.items() if c == 2], reverse=True)
        three = pairs[0]
        two = pairs[1]
        return (6, [three, three, three, two, two])

    # Flush
    if is_flush and not straight_ok:
        top_ranks = sorted(ranks, reverse=True)
        # Fill joker with highest missing rank
        if joker_count > 0:
            for filler in range(14, 1, -1):
                if filler not in top_ranks:
                    top_ranks = sorted(top_ranks + [filler], reverse=True)[:5]
                    break
        return (5, top_ranks[:5])

    # Straight
    if straight_ok:
        return (4, [straight_high])

    # Three of a kind
    if joker_count == 0 and counts[0] == 3:
        three = max(r for r, c in rank_counts.items() if c == 3)
        kickers = sorted([r for r in ranks if r != three or rank_counts[r] != 3], reverse=True)
        return (3, [three, three, three] + kickers[:2])
    if joker_count == 1 and counts[0] == 2:
        pair_rank = max(r for r, c in rank_counts.items() if c == 2)
        kickers = sorted([r for r in ranks if r != pair_rank], reverse=True)
        return (3, [pair_rank, pair_rank, pair_rank] + kickers[:2])
    if joker_count == 2 and counts:
        top = max(ranks)
        kickers = sorted([r for r in ranks if r != top], reverse=True)
        return (3, [top, top, top] + kickers[:2])

    # Two pair
    if joker_count == 0 and len([c for c in counts if c == 2]) >= 2:
        pairs = sorted([r for r, c in rank_counts.items() if c == 2], reverse=True)
        kicker = max([r for r, c in rank_counts.items() if c == 1], default=0)
        return (2, [pairs[0], pairs[0], pairs[1], pairs[1], kicker])

    # One pair
    if joker_count == 0 and counts[0] == 2:
        pair = max(r for r, c in rank_counts.items() if c == 2)
        kickers = sorted([r for r in ranks if rank_counts[r] == 1], reverse=True)
        return (1, [pair, pair] + kickers[:3])
    if joker_count == 1:
        # Joker makes a pair with the highest card
        top = max(ranks) if ranks else 14
        kickers = sorted([r for r in ranks if r != top], reverse=True)
        return (1, [top, top] + kickers[:3])

    # High card
    if joker_count > 0:
        top = 14  # joker becomes ace
        all_r = sorted([top] + ranks, reverse=True)[:5]
        return (0, all_r)
    return (0, sorted(ranks, reverse=True))

def compare_hands(h1, h2):
    """Returns 1 if h1 wins, -1 if h2 wins, 0 if tie."""
    r1 = hand_rank(h1)
    r2 = hand_rank(h2)
    if r1 > r2:
        return 1
    elif r1 < r2:
        return -1
    return 0

HAND_NAMES = {
    0: "High Card",
    1: "One Pair",
    2: "Two Pair",
    3: "Three of a Kind",
    4: "Straight",
    5: "Flush",
    6: "Full House",
    7: "Four of a Kind",
    8: "Straight Flush",
    9: "Five of a Kind",
}

def describe_hand(hand):
    r = hand_rank(hand)
    return HAND_NAMES[r[0]]

def simulate(n=500000):
    """
    Simulate: Player 1 has Jack + Joker (+ 3 random cards)
              Player 2 has 2 Aces (+ 3 random cards)
    """
    p1_wins = 0
    p2_wins = 0
    ties = 0

    jack_joker_hand_dist = Counter()
    aces_hand_dist = Counter()

    jack = [c for c in [('J', s) for s in SUITS]]  # all jacks

    for _ in range(n):
        deck = full_deck()

        # Pick a random Jack for player 1
        j_card = random.choice(jack)
        deck.remove(j_card)
        deck.remove(JOKER)

        # Pick 2 Aces for player 2
        aces_available = [c for c in deck if c[0] == 'A']
        if len(aces_available) < 2:
            continue
        ace1, ace2 = random.sample(aces_available, 2)
        deck.remove(ace1)
        deck.remove(ace2)

        # Deal remaining cards
        remaining = random.sample(deck, 6)
        p1_extra = remaining[:3]
        p2_extra = remaining[3:]

        hand1 = [j_card, JOKER] + p1_extra
        hand2 = [ace1, ace2] + p2_extra

        result = compare_hands(hand1, hand2)
        if result == 1:
            p1_wins += 1
        elif result == -1:
            p2_wins += 1
        else:
            ties += 1

        jack_joker_hand_dist[describe_hand(hand1)] += 1
        aces_hand_dist[describe_hand(hand2)] += 1

    total = p1_wins + p2_wins + ties
    print("=" * 60)
    print("  JOKER POKER SIMULATION: Jack+Joker vs Pair of Aces")
    print(f"  Simulations: {total:,}")
    print("=" * 60)
    print(f"\n  Jack + Joker hand wins: {p1_wins:>8,}  ({100*p1_wins/total:.2f}%)")
    print(f"  Pair of Aces hand wins: {p2_wins:>8,}  ({100*p2_wins/total:.2f}%)")
    print(f"  Ties:                   {ties:>8,}  ({100*ties/total:.2f}%)")
    print()
    print("  --- Jack+Joker hand breakdown ---")
    for hand, cnt in sorted(jack_joker_hand_dist.items(), key=lambda x: -x[1]):
        print(f"    {hand:<20} {cnt:>8,}  ({100*cnt/total:.2f}%)")
    print()
    print("  --- Pair of Aces hand breakdown ---")
    for hand, cnt in sorted(aces_hand_dist.items(), key=lambda x: -x[1]):
        print(f"    {hand:<20} {cnt:>8,}  ({100*cnt/total:.2f}%)")
    print("=" * 60)

if __name__ == "__main__":
    random.seed(42)
    simulate(500000)
