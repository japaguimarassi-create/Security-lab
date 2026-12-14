import json
import os
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "dist" / "violet-district-models"
MANIFEST_PATH = ROOT / "violet-district" / "assets" / "manifest.json"
LUA_PATH = ROOT / "violet-district" / "src" / "shared" / "GeneratedAssets.lua"
MESHY_BASE = "https://api.meshy.ai/openapi/v2"
TRIPO_BASE = "https://openapi.tripo3d.ai/v3"
ROBLOX_BASE = "https://apis.roblox.com/assets/v1"
POLL_INTERVAL = 10
MAX_WAIT_SECONDS = 2400
MAX_ASSET_BYTES = 20 * 1024 * 1024

BUILDINGS = {
    "TownHall": {
        "name": "Violet District Town Hall",
        "prompt": "A complete standalone Roblox classic low-poly town hall building, large square quadrangular stone foundation wider than the upper building, broad raised plinth, symmetrical blocky facade, three floors, cream stone walls, warm sandstone trim, deep violet and gold accents, tall rectangular blue glass windows, grand double entrance, short stairs, decorative clock tower, clean roof parapet, crisp bevels, visually attractive game-ready stylized architecture, full building, centered, isolated, no terrain, no people, no text or logos, front entrance facing forward."
    },
    "PoliceHeadquarters": {
        "name": "Violet District Police Headquarters",
        "prompt": "A complete standalone Roblox classic low-poly police headquarters, large square quadrangular dark-stone foundation wider than the upper building, broad raised plinth, symmetrical blocky facade, three floors, muted blue-gray walls, navy trim, blue and white accents, large rectangular glass windows, prominent double entrance, front steps, simple rooftop police light structure, clean roof parapet, crisp bevels, visually attractive game-ready stylized architecture, full building, centered, isolated, no terrain, no people, no text or logos, front entrance facing forward."
    },
    "MedicalClinic": {
        "name": "Violet District Medical Clinic",
        "prompt": "A complete standalone Roblox classic low-poly medical clinic, large square quadrangular pale-stone foundation wider than the upper building, broad raised plinth, two floors, bright ivory walls, sage green and turquoise accents, wide symmetrical facade, large rectangular blue glass windows, central double entrance, accessible front steps and ramp, clean roof parapet, small rooftop medical cross as a simple geometric symbol, crisp bevels, visually attractive game-ready stylized architecture, full building, centered, isolated, no terrain, no people, no letters or logos, front entrance facing forward."
    },
    "MarketHall": {
        "name": "Violet District Market Hall",
        "prompt": "A complete standalone Roblox classic low-poly district market hall, large square quadrangular terracotta foundation wider than the upper building, broad raised plinth, one tall floor, warm cream plaster walls, terracotta and orange trim, symmetrical blocky storefront, broad glass shop windows, three striped geometric awnings, double entrance, decorative roof parapet, crisp bevels, colorful but coherent materials, visually attractive game-ready stylized architecture, full building, centered, isolated, no terrain, no people, no readable text or logos, front entrance facing forward."
    },
    "WestApartments": {
        "name": "Violet District West Apartments",
        "prompt": "A complete standalone Roblox classic low-poly residential apartment building, large square quadrangular dark-stone foundation wider than the upper building, broad raised plinth, three floors, soft lavender-gray walls, deep violet trim, regular grid of large rectangular blue glass windows, balconies with simple square railings, double entrance, clean flat roof parapet, crisp bevels, attractive balanced blocky architecture, game-ready stylized building, full building, centered, isolated, no terrain, no people, no text or logos, front entrance facing forward."
    },
    "EastWarehouse": {
        "name": "Violet District East Warehouse",
        "prompt": "A complete standalone Roblox classic low-poly urban warehouse, large square quadrangular concrete foundation wider than the upper building, broad raised plinth, two floors, cool gray industrial walls, dark metal trim, warm ochre accents, tall rectangular roll-up loading doors, smaller blue glass upper windows, prominent front entrance, roof vents and clean parapet, crisp bevels, attractive readable silhouette, game-ready stylized architecture, full building, centered, isolated, no terrain, no people, no text or logos, front entrance facing forward."
    },
    "BanditHideout": {
        "name": "Violet District Bandit Hideout",
        "prompt": "A complete standalone Roblox classic low-poly bandit hideout and industrial depot, large square quadrangular dark-stone foundation wider than the upper building, broad raised plinth, two floors, charcoal and muted plum walls, restrained crimson and violet accents, reinforced blocky corners, barred rectangular windows, heavy double entrance, rooftop lookout details, industrial vents, clean roof parapet, crisp bevels, visually attractive game-ready stylized architecture, full building, centered, isolated, no terrain, no people, no weapons, no readable text or logos, front entrance facing forward."
    },
    "ArenaTower": {
        "name": "Violet District Arena Watchtower",
        "prompt": "A complete standalone classic Roblox low-poly arena watchtower, very broad square quadrangular dark slate foundation clearly wider than the tower shaft on all four sides, stepped raised square plinth, thick four-sided rectangular tower body, large blue observation windows, wide square upper observation deck, block battlements, clean flat roof, restrained violet metal trim, bold symmetrical orthogonal silhouette, crisp beveled block edges, attractive readable proportions for mobile game distance, game-ready textured PBR materials, full isolated structure, centered bottom origin, no terrain, no scenery, no characters, no text, no logos, no floating parts."
    }
}

def require_env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required GitHub secret: {name}")
    return value

def check_response(response, service):
    if not response.ok:
        excerpt = response.text[:1200]
        raise RuntimeError(f"{service} HTTP {response.status_code}: {excerpt}")
    try:
        return response.json()
    except ValueError as exc:
        raise RuntimeError(f"{service} returned invalid JSON") from exc

def wait_until(predicate, label, timeout=MAX_WAIT_SECONDS):
    started = time.monotonic()
    while time.monotonic() - started < timeout:
        result = predicate()
        if result is not None:
            return result
        time.sleep(POLL_INTERVAL)
    raise TimeoutError(f"Timed out while waiting for {label}")

def meshy_generate(prompt, api_key):
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "prompt": prompt,
        "ai_model": "meshy-t2.5",
        "target_polycount": 12000,
        "should_texture": True,
        "texture_model": "meshy-7",
        "texture_prompt": "Classic Roblox-inspired low-poly architectural materials, clean solid colors, smooth painted stone, warm trim, restrained violet accents, clear blue glass, subtle roughness, no baked shadows, no text.",
        "auto_size": True,
        "origin_at": "bottom",
        "target_formats": ["glb"]
    }
    created = check_response(
        requests.post(f"{MESHY_BASE}/text-to-3d", headers=headers, json=payload, timeout=120),
        "Meshy create"
    )
    task_id = created.get("id") or created.get("task_id")
    if not task_id:
        raise RuntimeError(f"Meshy did not return a task ID: {created}")

    def poll():
        task = check_response(
            requests.get(f"{MESHY_BASE}/tasks/{task_id}", headers=headers, timeout=60),
            "Meshy task query"
        )
        status = str(task.get("status", "")).upper()
        print(f"Meshy task {task_id}: {status} {task.get('progress', 0)}%", flush=True)
        if status == "SUCCEEDED":
            output = task.get("output") or {}
            urls = output.get("model_urls") or {}
            url = urls.get("glb")
            if not url:
                raise RuntimeError(f"Meshy task succeeded without a GLB: {task}")
            return url
        if status in {"FAILED", "CANCELED", "CANCELLED"}:
            raise RuntimeError(f"Meshy task failed: {task.get('task_error') or task}")
        return None

    return wait_until(poll, f"Meshy task {task_id}")

def tripo_generate(prompt, api_key):
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "prompt": prompt,
        "model": "P2-20260801",
        "face_limit": 12000,
        "texture": True,
        "pbr": True,
        "texture_quality": "standard",
        "auto_size": True
    }
    created = check_response(
        requests.post(f"{TRIPO_BASE}/generation/text-to-model", headers=headers, json=payload, timeout=120),
        "Tripo create"
    )
    data = created.get("data") or {}
    task_id = data.get("task_id")
    if not task_id:
        raise RuntimeError(f"Tripo did not return a task ID: {created}")

    def poll():
        task_response = check_response(
            requests.get(f"{TRIPO_BASE}/tasks/{task_id}", headers=headers, timeout=60),
            "Tripo task query"
        )
        task = task_response.get("data") or {}
        status = str(task.get("status", "")).lower()
        print(f"Tripo task {task_id}: {status} {task.get('progress', 0)}%", flush=True)
        if status == "success":
            output = task.get("output") or {}
            url = output.get("model_url")
            if not url:
                raise RuntimeError(f"Tripo task succeeded without a model URL: {task}")
            return url
        if status in {"failed", "cancelled", "banned", "expired"}:
            raise RuntimeError(f"Tripo task failed: {task.get('error_message') or task}")
        return None

    return wait_until(poll, f"Tripo task {task_id}")

def download_model(url, destination):
    response = requests.get(url, timeout=180)
    if not response.ok:
        raise RuntimeError(f"Model download failed with HTTP {response.status_code}")
    if not response.content.startswith(b"glTF"):
        raise RuntimeError("Downloaded model is not a valid binary GLB")
    if len(response.content) > MAX_ASSET_BYTES:
        raise RuntimeError(f"GLB is larger than Roblox's 20 MB upload limit: {len(response.content)} bytes")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(response.content)
    print(f"Downloaded {destination.name}: {len(response.content)} bytes", flush=True)

def upload_to_roblox(model_path, display_name, api_key, user_id):
    headers = {"x-api-key": api_key}
    metadata = {
        "assetType": "Model",
        "displayName": display_name[:50],
        "description": "Violet District stylized low-poly Roblox architecture generated for this experience.",
        "creationContext": {"creator": {"userId": str(user_id)}}
    }
    with model_path.open("rb") as model_file:
        response = requests.post(
            f"{ROBLOX_BASE}/assets",
            headers=headers,
            data={"request": json.dumps(metadata)},
            files={"fileContent": (model_path.name, model_file, "model/gltf-binary")},
            timeout=180
        )
    operation = check_response(response, "Roblox asset upload")
    operation_path = operation.get("path", "")
    if not operation_path.startswith("operations/"):
        raise RuntimeError(f"Roblox did not return an asset operation path: {operation}")

    operation_id = operation_path.split("/", 1)[1]

    def poll():
        current = check_response(
            requests.get(f"{ROBLOX_BASE}/operations/{operation_id}", headers=headers, timeout=60),
            "Roblox asset operation"
        )
        if current.get("done"):
            if current.get("error"):
                raise RuntimeError(f"Roblox asset upload failed: {current['error']}")
            asset = current.get("response") or {}
            asset_id = asset.get("assetId")
            if not asset_id:
                raise RuntimeError(f"Roblox completed upload without assetId: {current}")
            return int(asset_id)
        return None

    return wait_until(poll, f"Roblox asset operation {operation_id}", timeout=900)

def load_manifest():
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"preferredProvider": "Tripo", "buildings": {}}

def save_manifest_and_lua(manifest):
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    lines = [
        "local Assets = {",
        f'    PreferredProvider = "{manifest.get("preferredProvider", "Tripo")}",',
        "    Buildings = {"
    ]
    for key in BUILDINGS:
        entry = manifest.get("buildings", {}).get(key, {})
        meshy_id = int(entry.get("Meshy", 0) or 0)
        tripo_id = int(entry.get("Tripo", 0) or 0)
        lines.append(f"        {key} = {{ Meshy = {meshy_id}, Tripo = {tripo_id} }},")
    lines += [
        "    },",
        "}",
        "",
        "function Assets.GetAssetId(name)",
        "    local entry = Assets.Buildings[name]",
        "    if not entry then return nil end",
        "    local preferred = entry[Assets.PreferredProvider]",
        "    if type(preferred) == 'number' and preferred > 0 then return preferred end",
        "    local alternate = Assets.PreferredProvider == 'Tripo' and entry.Meshy or entry.Tripo",
        "    if type(alternate) == 'number' and alternate > 0 then return alternate end",
        "    return nil",
        "end",
        "",
        "return Assets",
        ""
    ]
    LUA_PATH.write_text("\n".join(lines), encoding="utf-8")

def main():
    building_choice = os.environ.get("BUILDING", "TownHall")
    provider_choice = os.environ.get("PROVIDER", "tripo").lower()
    if building_choice == "all":
        selected = list(BUILDINGS)
    elif building_choice in BUILDINGS:
        selected = [building_choice]
    else:
        raise ValueError(f"Unknown BUILDING value: {building_choice}")

    providers = ["meshy", "tripo"] if provider_choice == "both" else [provider_choice]
    if any(provider not in {"meshy", "tripo"} for provider in providers):
        raise ValueError(f"Unknown PROVIDER value: {provider_choice}")

    provider_keys = {
        "meshy": os.environ.get("MESHY_API_KEY", "").strip(),
        "tripo": os.environ.get("TRIPO_API_KEY", "").strip()
    }
    for provider in providers:
        if not provider_keys[provider]:
            raise RuntimeError(f"Set the {provider.upper()}_API_KEY repository secret before starting this workflow.")

    roblox_api_key = require_env("ROBLOX_API_KEY")
    roblox_user_id = require_env("ROBLOX_USER_ID")
    DIST.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    manifest.setdefault("buildings", {})
    manifest["preferredProvider"] = "Tripo"

    for building_key in selected:
        spec = BUILDINGS[building_key]
        entry = manifest["buildings"].setdefault(building_key, {})
        for provider in providers:
            filename = f"{building_key}-{provider}.glb"
            output_path = DIST / filename
            print(f"Generating {building_key} with {provider}...", flush=True)
            if provider == "meshy":
                model_url = meshy_generate(spec["prompt"], provider_keys[provider])
            else:
                model_url = tripo_generate(spec["prompt"], provider_keys[provider])
            download_model(model_url, output_path)
            asset_id = upload_to_roblox(
                output_path,
                f"VD {building_key} {provider.title()}",
                roblox_api_key,
                roblox_user_id
            )
            entry[provider.title()] = asset_id
            print(f"Uploaded {building_key} via {provider}: Roblox asset {asset_id}", flush=True)

    save_manifest_and_lua(manifest)
    print(json.dumps(manifest, indent=2), flush=True)

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ASSET_PIPELINE_ERROR: {error}", file=sys.stderr)
        raise
