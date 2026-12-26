"""Validate the marketing brief shared by the form, host and project export."""
def read_campaign(data):
    if "campaign" not in data:
        return None  # Projects exported before brand briefs existed.
    campaign = data["campaign"]
    if not isinstance(campaign, dict):
        raise ValueError("品牌简报格式无效")
    result = {}
    for key, title, limit in (("brand", "品牌", 120), ("audience", "目标人群", 400), ("objective", "核心目的", 200)):
        value = campaign.get(key)
        if not isinstance(value, str) or not 0 < len(value.strip()) <= limit:
            raise ValueError(f"请填写{title}（最多 {limit} 字）")
        result[key] = value.strip()
    if result["objective"] in ("其他", "__other__"):
        raise ValueError("选择其他时，请写下本片的具体目的")
    return result
