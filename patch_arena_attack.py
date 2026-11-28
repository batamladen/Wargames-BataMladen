#!/usr/bin/env python3
"""
Adds a per-warrior attack animation to your latest arena.html.

  python patch_arena_attack.py arena.html

Your file is backed up as arena.html.bak first. If it does not look like the expected
version, nothing is changed and you are told why.
"""
import shutil
import sys

WARRIORS_BLOCK = '''  // Warrior look by arena aura: he uses the last tier whose `from` is <= his arena AP.
  // Tiers: 0-20, 20-40, 40-60, 60-80. At 80+ AP he keeps the last look.
  // Per tier (only from and img are required):
  //   img     = idle gif                  attack = gif played once when he strikes after a correct flag
  //   w, dx   = idle sprite width in % of the stage (default 13), nudge left (-) / right (+)
  //   aw      = attack sprite width in % of the stage (a bigger gif canvas needs a bigger aw)
  //   adx     = nudge the attack sprite left (-) / right (+)      ab = its bottom edge in % (default 19.5)
  //   ax      = where his body sits inside the attack gif: 0 = left edge, 1 = right edge (default 0.453)
  //   impact  = ms until the strike lands and the monster is hit (default 280), ms = length of the attack gif (default 620)
  const WARRIORS = [
    { from: 0,  img: "/images/arena/warrior-idle.gif", attack: "/images/arena/warrior-attack.gif", aw: 37.3 },
    { from: 20, img: "/images/arena/warrior-2.gif",    attack: "/images/arena/warrior-2-attack.gif" },
    { from: 40, img: "/images/arena/warrior-3.gif",    attack: "/images/arena/warrior-3-attack.gif" },
    { from: 60, img: "/images/arena/warrior-4.gif",    attack: "/images/arena/warrior-4-attack.gif" },
  ];
  const HERO_W = 13, HERO_LEFT = 12, HERO_BODY = 1;   // must match .spr.hero in the CSS (HERO_BODY = body centre vs sprite centre, in %)
  let attacking = false;                              // true while the attack gif plays

'''

RENDER_BLOCK = '''    // Warrior look follows the same arena aura (not while he is mid-attack)
    if (!attacking) setHero(warriorAt(aura), false, false);

'''

FUNCTIONS = '''  function warriorAt(aura) {
    return [...WARRIORS].reverse().find(t => aura >= t.from) || WARRIORS[0];
  }

  // Width/position of the warrior sprite: the idle look, or the (wider) attack gif lined up on the same body spot
  function sizeHero(wd, atk) {
    const img = document.getElementById("heroImg");
    if (!img) return;
    const w = wd.w ?? HERO_W, dx = wd.dx || 0;
    if (atk) {
      const aw = wd.aw ?? 37.3, ax = wd.ax ?? 0.453;
      const bodyX = HERO_LEFT + HERO_W / 2 + dx + HERO_BODY;
      img.style.width = aw + "%";
      img.style.left = (bodyX - ax * aw + (wd.adx || 0)) + "%";
      img.style.bottom = (wd.ab ?? 19.5) + "%";
    } else {
      img.style.width = w + "%";
      img.style.left = (HERO_LEFT + (HERO_W - w) / 2 + dx) + "%";
      img.style.bottom = "";
    }
  }

  // Swap the warrior sprite. restart=true forces a one-shot gif (attack) to play from frame 1.
  function setHero(wd, restart, atk) {
    const img = document.getElementById("heroImg");
    if (!img) return;
    const src = atk ? wd.attack : wd.img;
    sizeHero(wd, atk);
    if (!restart && img.dataset.src === src) return;
    img.dataset.src = src;
    if (!atk) img.onerror = () => { img.onerror = null; img.dataset.src = WARRIORS[0].img; sizeHero(WARRIORS[0], false); img.src = WARRIORS[0].img; };
    img.src = restart ? src + "?t=" + Date.now() : src;
  }

  // The warrior strikes (his gif depends on the tier he is in); the monster is hit when it lands
  function playAttack(aura, onImpact) {
    const wd = warriorAt(aura);
    const hero = document.getElementById("heroImg");
    if (!hero || !wd.attack || attacking) { onImpact(); return; }
    attacking = true;
    let landed = false;
    const impact = () => { if (!landed) { landed = true; onImpact(); } };
    const finish = () => {
      if (!attacking) return;
      attacking = false;
      hero.onerror = null;
      setHero(warriorAt(arenaPoints), false, false);   // back to idle (the new look if he levelled up)
    };
    setHero(wd, true, true);
    hero.onerror = () => { finish(); impact(); };       // attack gif missing: just show the hit
    setTimeout(impact, wd.impact ?? 280);
    setTimeout(finish, wd.ms ?? 620);
  }

'''

SUBMIT_OLD = "playStrike(prevPoints, arenaPoints, data.already_solved ? 0 : (data.damage || 0));"
SUBMIT_NEW = '''const dmg = data.already_solved ? 0 : (data.damage || 0);
          if (dmg > 0) playAttack(prevPoints, () => playStrike(prevPoints, arenaPoints, dmg));
          else playStrike(prevPoints, arenaPoints, 0);'''


def once(text, marker):
    n = text.count(marker)
    if n != 1:
        raise ValueError(f"expected 1 match, found {n} for: {marker[:70]!r}")
    return text.index(marker)


def between(text, start, end, new):
    a = once(text, start)
    b = once(text, end)
    if b < a:
        raise ValueError(f"markers in the wrong order: {start[:50]!r}")
    return text[:a] + new + text[b:]


def main(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    try:
        text = between(text, "  // Warrior look by arena aura", "  // Challenges are loaded from the API", WARRIORS_BLOCK)
        text = between(text, "    // Warrior look follows the same arena aura", '    document.getElementById("monsterName").textContent', RENDER_BLOCK)
        marker = "  // Plays the fight after a correct flag"
        i = once(text, marker)
        text = text[:i] + FUNCTIONS + text[i:]
        once(text, SUBMIT_OLD)
        text = text.replace(SUBMIT_OLD, SUBMIT_NEW)
    except ValueError as e:
        print(f"SKIPPED {path}: {e}. Nothing was changed.")
        return
    shutil.copyfile(path, path + ".bak")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"Patched {path} (backup: {path}.bak)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1])