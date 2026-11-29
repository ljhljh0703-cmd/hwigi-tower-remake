"""Compare a player checkout with the frozen free player. Never installs or promotes art."""
import argparse
import base64
import hashlib
import io
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageChops

GAME = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GAME / "art-source/hero"))
from read_keys import read_keys

BASE = GAME / "art-source/player-review"
KIT_HASH = "de599e4d1736d489267c7034002c1cb847e82b55ff2d55d2f3e9484681d5ad19"
TRANSITIONS = [("방어 충격", "guard", "guard-brace"), ("공격 후속", "attack", "attack-follow"),
               ("대기", "idle", "idle-breathe"), ("직접 피격 회복", "hit", "recover")]
VIEWS = [f"{w}-{action}" for w in (320, 390) for action in ("guard", "attack")]
LOAD_LAYERS = ("Fingers", "Sword arm", "Coat", "Legs")
FIXTURE = GAME / "smoke/fixtures/player-slime-save.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def compose(layers, omit=None):
    result = Image.new("RGBA", next(iter(layers.values())).size)
    for name, im in layers.items():
        if name != omit:
            result.alpha_composite(im)
    return result


def changed(a, b):
    if a.size != b.size:
        raise ValueError("비교할 두 프레임의 셀 크기가 다릅니다")
    channels = ImageChops.difference(a, b).split()
    delta = channels[0]
    for channel in channels[1:]:
        delta = ImageChops.lighter(delta, channel)
    return a.width*a.height - delta.histogram()[0]


def transition(before, after):
    counts = {name: changed(im, after[name]) for name, im in before.items()}
    a, b = compose(before, "Sword"), compose(after, "Sword")
    ab, bb = a.getbbox(), b.getbbox()
    if not ab or not bb:
        raise ValueError("검을 제외한 몸 그림이 비어 있습니다")
    body = changed(a, b)
    load = changed(compose({n: before[n] for n in LOAD_LAYERS[::-1]}),
                   compose({n: after[n] for n in LOAD_LAYERS[::-1]}))
    movement = [bb[0]-ab[0], bb[1]-ab[1]]
    if not body:
        finding = "몸 고정" if counts["Sword"] else "같은 몸·무기"
    elif a.crop(ab).size == b.crop(bb).size and a.crop(ab).tobytes() == b.crop(bb).tobytes():
        finding = "몸 전체 평행이동"
    elif not load:
        finding = "손·팔·몸통·다리 고정"
    elif all(before[n].getchannel("A").tobytes() == after[n].getchannel("A").tobytes() for n in before if n != "Sword"):
        finding = "몸 레이어 윤곽 동일·내부 색 변화"
    else:
        finding = "몸 형태 변화 관찰"
    return dict(layers=counts, body_pixels=body, load_pixels=load, delta_origin=movement, finding=finding)


def read_art(game, reference, scratch):
    folder = game / "art-source/hero"
    meta = json.loads((folder / "hero.json").read_text(encoding="utf-8"))
    keys = list(meta["poses"])
    layers = read_keys(folder / "hero.aseprite", keys, meta["layers"], tuple(meta["size"]))
    baseline_meta = json.loads(reference.read("art-source/hero/hero.json"))
    digest_input = hashlib.sha256()
    exports, baseline_same = {}, set(keys) == set(baseline_meta["poses"])
    for key, parts in layers.items():
        path = "public/art/hero-" + key + ".png"
        data = (game / path).read_bytes()
        with Image.open(io.BytesIO(data)) as im:
            if im.size != tuple(meta["size"]) or im.convert("RGBA").tobytes() != compose(parts).tobytes():
                raise ValueError(f"편집 원본과 게임 PNG가 다릅니다: {key}")
        exports[key] = digest(data)
        digest_input.update(key.encode()+bytes.fromhex(exports[key]))
        if path not in reference.namelist() or data != reference.read(path):
            baseline_same = False
    for path in ["art-source/hero/hero.aseprite", "art-source/hero/hero.json", "src/hero-geometry.json",
                 "src/hero-contact-rows.json", "public/art/golem-parry.png", "public/art/golem-counter.png"]:
        data = (game/path).read_bytes()
        digest_input.update(path.encode()+hashlib.sha256(data).digest())
        if data != reference.read(path):
            baseline_same = False
    ref_folder = scratch / "baseline.aseprite"
    ref_folder.write_bytes(reference.read("art-source/hero/hero.aseprite"))
    ref = read_keys(ref_folder, list(baseline_meta["poses"]), baseline_meta["layers"], tuple(baseline_meta["size"]))
    results, holds = [], []
    for label, first, last in TRANSITIONS:
        row = transition(layers[first], layers[last])
        row.update(label=label, keys=[first,last], reference=transition(ref[first], ref[last])["finding"])
        if label in ("방어 충격", "공격 후속") and row["finding"] != "몸 형태 변화 관찰":
            holds.append(label+" · "+row["finding"])
        results.append(row)
    idle_keys = [k for k in keys if k == "idle" or k.startswith("idle-")]
    feet = []
    for key in idle_keys:
        foot_y = meta["pivot"][1] - 1
        image = compose(layers[key]).getchannel("A")
        feet.append(image.crop((0,foot_y,image.width,foot_y+1)).tobytes())
    return dict(asset_sha256=digest_input.hexdigest(), baseline_same=baseline_same, exports=exports, transitions=results,
                holds=holds, idle_keys=idle_keys, idle_sole_masks=len(set(feet)))


def film(images, target):
    frames, durations = [], []
    for phase, limit in [("idle",1250),("exchange",2100)]:
        seq = [i for i in images if i["phase"] == phase]
        if not seq:
            raise ValueError(f"렌더 캡처 누락: {phase}")
        for ix, item in enumerate(seq):
            with Image.open(io.BytesIO(base64.b64decode(item["png"]))) as src:
                frames.append(src.convert("RGB"))
            end = seq[ix+1]["ms"] if ix+1 < len(seq) else limit
            durations.append(max(10, 10 * round((end-item["ms"])/10)))
    frames[0].save(target, save_all=True, append_images=frames[1:], duration=durations, loop=0, disposal=1)


def read_runs(folder, art):
    runs = {}
    for view in VIEWS:
        file = folder/view/"run.json"
        data = json.loads(file.read_text(encoding="utf-8"))
        samples = data["samples"]
        if data["action"] != view.split("-")[1] or str(data["viewport"]["width"]) != view.split("-")[0]:
            raise ValueError("입력 또는 뷰포트 불일치: "+view)
        if not samples or any(data["hashes"].get(s["pose"]) != art["exports"][s["pose"]] for s in samples):
            raise ValueError("브라우저에서 그린 PNG와 후보 에셋의 지문 불일치: "+view)
        observed_idle = {s["pose"] for s in samples if s["phase"]=="idle"}
        data["idle_seen"] = len(observed_idle)
        data["idle_unseen"] = sorted(set(art["idle_keys"])-observed_idle)
        data["exchange"] = [s["pose"] for s in samples if s["phase"]=="exchange"]
        images = data.pop("images")
        data["clip_window_ms"] = {phase: max(i["ms"] for i in images if i["phase"] == phase)
                                  for phase in ("idle","exchange")}
        film(images,folder/(view+".gif"))
        runs[view] = data
        # Replace the temporary base64 images with the verified trace and the timed GIF.
        save_json(file, data)
    return runs


def browser_trials(game, out):
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    node = shutil.which("node")
    if not npm or not node:
        raise ValueError("게임 빌드에 필요한 Node.js와 npm을 찾을 수 없습니다")
    subprocess.run([npm, "run", "build"], cwd=game, check=True)
    env = os.environ.copy()
    env.update(HWIGI_MOTION_OUTPUT=str(out), HWIGI_SMOKE_DIST=str(game/"dist"))
    if os.name=="nt":
        env.setdefault("HWIGI_SMOKE_CHANNEL","msedge")
    command = [node, str(GAME/"node_modules/@playwright/test/cli.js"), "test", "smoke/player-motion-review.spec.mjs",
               "--workers=1", "--reporter=line", "--output", str(out/"playwright")]
    subprocess.run(command, cwd=GAME, env=env, check=True)


def bundle_image(data):
    return '<img alt="실제 전투 재생" src="data:image/gif;base64,'+base64.b64encode(data).decode()+'">'


def blind_review(out, reference):
    rng = random.SystemRandom()
    keys = {}
    clips = [(version, view) for view in VIEWS for version in ("기준본", "이번 빌드")]
    rng.shuffle(clips)
    page = ["<!doctype html><html lang='ko'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>익명 전투 판독</title>",
            "<style>body{max-width:860px;margin:28px auto;padding:0 12px;font:16px/1.6 sans-serif}img{max-width:100%;image-rendering:pixelated}figure{margin:28px 0}</style>",
            "<h1>익명 전투 판독</h1><p>각 장면을 한 번 본 뒤 첫인상을 기록한다. 누가 무엇을 했는가? 준비에서 예상한 방향과 실제 몸동작이 이어졌는가? 중간에 다른 행동처럼 보였다면 그 순간을 적는다. 얼굴과 무기는 어떻게 보였는가? 어느 발이 버티고 무엇이 먼저 움직였는가? 기록 뒤에만 판정표를 연다.</p>"]
    for i,(version, view) in enumerate(clips,1):
        key = f"{i:02d}"
        keys[key] = dict(version=version,view=view)
        gif = reference.read(view+".gif") if version == "기준본" else (out/(view+".gif")).read_bytes()
        page.append("<figure><figcaption>"+key+"</figcaption>"+bundle_image(gif)+"</figure>")
    (out/"blind.html").write_text("\n".join(page)+"</html>",encoding="utf-8")
    save_json(out/"blind-key.json",keys)


def build_digest(game):
    h = hashlib.sha256()
    root = game/"dist"
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        h.update(path.relative_to(root).as_posix().encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def observed_pairs(game, runs):
    """Measure each unique change of drawing actually visible in the two clip windows."""
    base = game/"art-source/hero"
    meta = json.loads((base/"hero.json").read_bytes())
    layers = read_keys(base/"hero.aseprite",list(meta["poses"]),meta["layers"],tuple(meta["size"]))
    pairs = {}
    for run in runs.values():
        for phase, limit in run["clip_window_ms"].items():
            seq = [s for s in run["samples"] if s["phase"] == phase and s["ms"] <= limit]
            for first, second in zip(seq, seq[1:]):
                a,b = first["pose"],second["pose"]
                key = a+" → "+b
                if key not in pairs:
                    pairs[key] = dict(keys=[a,b], **transition(layers[a],layers[b]))
    return pairs


def png_strip(game, keys):
    frames = []
    for key in keys:
        with Image.open(game/"public/art"/("hero-"+key+".png")) as im:
            frames.append(im.convert("RGBA"))
    width,height = frames[0].size
    strip = Image.new("RGBA",(width*len(frames),height))
    for i,im in enumerate(frames):
        strip.paste(im,(i*width,0))
    output = io.BytesIO()
    strip.save(output,format="PNG")
    return '<img alt="같은 발 기준점의 두 키" src="data:image/png;base64,'+base64.b64encode(output.getvalue()).decode()+'">'


def report(out, state, art, runs, reference, game):
    lines = ["<!doctype html><html lang='ko'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>플레이어 검수 결과</title>",
             "<style>body{max-width:960px;margin:32px auto;padding:0 18px;background:#202827;color:#ece9db;font:16px/1.6 'Malgun Gothic',sans-serif}h1{font-size:28px}h2{margin-top:26px;font-size:20px}td,th{text-align:left;padding:6px 9px;border-bottom:1px solid #53625a}table{border-collapse:collapse}img{max-width:100%;image-rendering:pixelated}small{color:#c2c7b7}.pair{display:flex;gap:12px;flex-wrap:wrap}figure{margin:0}figcaption{color:#cfbc98}</style>",
             "<h1>"+escape(state)+"</h1>",
             "<p>사용 기준은 LuizMelo의 Fantasy Warrior와 회귀탑에 적용한 무료 플레이어다. 방어 충격·공격 후속에서 몸이 고정되거나 통째로 이동하면 교체를 보류한다. 몸의 변화가 검출된 경우에도 힘의 전달과 얼굴·무기 판독은 실제 그림에서 검토한다.</p>",
             "<h2>발 기준을 고정한 인접 프레임</h2><table><tr><th>동작</th><th>무료 기준본</th><th>이번 관찰</th><th>검 / 몸 변화(px)</th></tr>"]
    for t in art["transitions"]:
        lines.append(f"<tr><td>{t['label']}</td><td>{t['reference']}</td><td>{t['finding']}</td><td>{t['layers']['Sword']} / {t['body_pixels']}</td></tr>")
    lines.append(f"</table><p>대기 {len(art['idle_keys'])}키 · 발바닥 마지막 행의 서로 다른 마스크 {art['idle_sole_masks']}종. 레이어별 변화는 report.json에 기록한다.</p>")
    if not runs:
        lines.append("<p>이 실행은 편집 원본과 게임 PNG까지 검사했다. 실제 빌드 재생은 대기 상태다.</p>")
    for view, run in runs.items():
        action="방어" if view.endswith("guard") else "직격"
        health_point = "방어 직후 해금창" if view.endswith("guard") else "공격 후 다음 턴"
        lines.append(f"<h2>{view.split('-')[0]}px · {action}</h2><p>시드 {run['seed']} · 주사위 {escape(str(run['dice']))} · {health_point}에서 내 체력 {run['hp'][0]} / 적 체력 {run['hp'][1]} · 실제 대기 {run['idle_seen']}키</p>")
        if run["idle_unseen"]:
            lines.append("<p>캡처 구간에서 관찰되지 않은 대기 키 "+escape(", ".join(run["idle_unseen"]))+"</p>")
        lines.append('<div class="pair"><figure><figcaption>고정한 무료 기준본</figcaption>'+bundle_image(reference.read(view+".gif"))+"</figure><figure><figcaption>이번 빌드</figcaption>"+bundle_image((out/(view+".gif")).read_bytes())+"</figure></div>")
        seq = [f"{s['ms']}ms {s['pose']}" for s in run["samples"] if s["phase"]=="exchange" and s["ms"]<=run["clip_window_ms"]["exchange"]]
        lines.append("<details><summary>첫 전투 자세부터 실제 표시 시각</summary><p>"+escape(" · ".join(seq))+"</p></details>")
    if art.get("observed_pairs"):
        lines.append("<h2>실제로 이어진 그림의 픽셀 변화</h2><p>캐릭터가 화면에서 전진한 거리는 제외하고 같은 원본 셀 좌표에서 비교했다. 같은 전환이 반복되면 한 번만 싣는다. 각 항목을 열면 앞뒤 그림과 레이어별 RGBA 변경 픽셀 수가 나온다.</p>")
        for key, item in art["observed_pairs"].items():
            counts = " · ".join(f"{n} {v}px" for n,v in item["layers"].items())
            lines.append("<details><summary>"+escape(key)+"</summary>"+png_strip(game,item["keys"])+"<p>"+escape(counts)+"</p></details>")
    lines.append("<h2>다음 판단</h2><p>"+escape(" / ".join(art["holds"]) if art["holds"] else "기계 검사상 확정 결함 없음 · 독립 시각 검토 대기")+"</p><p>현재 플레이는 무료판으로 계속한다. 교체 요청이 들어오면 해당 동작 한 개만 별도 후보에서 고치고 같은 입력과 다른 자세·화면폭에서 다시 실행한다. 정상 속도에서 지지발, 손·어깨와 천의 선후, 얼굴과 장비 판독을 확인한 뒤 채택 여부를 기록한다.</p></html>")
    (out/"report.html").write_text("\n".join(lines),encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, help="별도 후보 게임 체크아웃. 생략하면 무료 기준본 유지 모드")
    parser.add_argument("--art-only", action="store_true", help="작업 중 레이어/PNG만 확인")
    parser.add_argument("--out", type=Path, help="새 실행 폴더를 만들 상위 디렉터리")
    opts = parser.parse_args()
    game = opts.candidate.resolve() if opts.candidate else GAME
    parent = (opts.out or GAME/"art-review-runs").resolve()
    parent.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="player-",dir=parent))
    try:
        kit = BASE/"free-player.zip"
        if digest(kit.read_bytes()) != KIT_HASH:
            raise ValueError("고정한 무료 기준본 ZIP 지문 불일치")
        with ZipFile(kit) as reference:
            art = read_art(game, reference, out)
        if not opts.candidate and not art["baseline_same"]:
            raise ValueError("기준 모드에서 다른 플레이어가 발견됐습니다. 후보 체크아웃으로 검사하세요.")
        runs = {}
        build = None
        if not opts.art_only:
            browser_trials(game, out)
            build = build_digest(game)
            runs = read_runs(out, art)
        state = "무료 기준본 유지"
        code = 0
        if opts.candidate:
            state, code = ("교체 보류",2) if art["holds"] else ("실전·독립 검토 대기" if not runs else "독립 검토 대기",3)
        elif opts.art_only:
            state += " · 실전 미실행"
        with ZipFile(BASE/"free-combat.zip") as replay:
            if digest((BASE/"free-combat.zip").read_bytes()) != REPLAY_HASH:
                raise ValueError("기준 재생 지문 불일치")
            frozen = json.loads(replay.read("manifest.json"))
            if frozen["fixture_sha256"] != digest(FIXTURE.read_bytes()):
                raise ValueError("기준 전투 세이브가 바뀌었습니다")
            for view, data in runs.items():
                for field in ("viewport", "seed", "dice", "action", "hp"):
                    if data[field] != frozen["views"][view][field]:
                        raise ValueError(f"무료 기준 전투와 다른 {field}: {view}")
            if runs:
                blind_review(out,replay)
                art["observed_pairs"] = observed_pairs(game,runs)
            report(out,state,art,runs,replay,game)
        save_json(out/"report.json",dict(status=state, frozen_kit_sha256=KIT_HASH, frozen_replay_sha256=REPLAY_HASH, build_sha256=build, replay_fixture_sha256=digest(FIXTURE.read_bytes()), art=art, runs=runs))
        if opts.candidate:
            notes = ["# 플레이어 교체 후보 작업 기록",f"현재 판정  {state}",f"실행 ID  {out.name}",
                     f"에셋 지문  {art['asset_sha256']}",f"빌드 지문  {build or '실전 미실행'}",
                     "재현된 보류 항목  "+(" / ".join(art["holds"]) or "없음"),
                     "## 이전 실패와 이번 수정","이전 실행 ID, 반례, 수정한 키와 의도를 적는다.",
                     "## 독립 판독","정답 공개 전의 관찰을 번호별로 적고 공개 후 입력·판본과 대조한다.",
                     "## 결론","무료본 유지 또는 교체 검토 근거와 미해결 동작을 적는다."]
            (out/"iteration.md").write_text("\n\n".join(notes)+"\n",encoding="utf-8")
        print(f"{state}: {out/'report.html'}")
        return code
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        save_json(out/"error.json",dict(status="검사 미완", error=str(error)))
        print(f"검사 미완: {error} ({out})",file=sys.stderr)
        return 1


REPLAY_HASH = "5e1a62c0455dd7bf214331f9247c1b2f22f3de934dd371c8b070b2506a881ed7"
if __name__ == "__main__":
    sys.exit(main())
