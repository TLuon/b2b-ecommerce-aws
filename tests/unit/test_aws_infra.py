"""Unit tests for Phase B4 — AWS SAM IaC, WAF/CloudWatch/Athena configs & EventBridge Contract C3."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT_DIR = str(Path(__file__).resolve().parents[2])
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pytest
import yaml

from backend.api import wire_phase_b1_contracts, wire_phase_b4_event_handlers
from backend.api.event_handlers import lambda_handler
from backend.common.contracts import (
    OrderConfirmedEvent,
    clear_local_event_handlers,
    publish_event,
)
from backend.database.client import LocalSQLiteClient, reset_db_singleton
from backend.database.redis_client import CacheClient, reset_cache_singleton
from backend.database.seed import seed_all
from backend.database.tables import PERSON_B_TABLES


class _CfnYamlLoader(yaml.SafeLoader):
    """YAML loader supporting AWS CloudFormation intrinsic short tags (!Ref, !Sub, !GetAtt, !Equals, !Not)."""


def _cfn_tag_constructor(loader: yaml.SafeLoader, tag_suffix: str, node: yaml.Node):
    if isinstance(node, yaml.ScalarNode):
        return {tag_suffix: loader.construct_scalar(node)}
    if isinstance(node, yaml.SequenceNode):
        return {tag_suffix: loader.construct_sequence(node)}
    if isinstance(node, yaml.MappingNode):
        return {tag_suffix: loader.construct_mapping(node)}
    return None


_CfnYamlLoader.add_multi_constructor("!", _cfn_tag_constructor)


@pytest.fixture()
def eventbridge_env():
    db = LocalSQLiteClient(":memory:")
    cache = CacheClient(force_memory=True)
    reset_db_singleton(db)
    reset_cache_singleton(cache)
    clear_local_event_handlers()
    seed_all(reset=True, db=db, cache=cache)
    wire_phase_b1_contracts()
    wire_phase_b4_event_handlers()
    yield db, cache
    clear_local_event_handlers()
    reset_db_singleton(None)
    reset_cache_singleton(None)


def test_sam_template_matches_all_11_person_b_tables_and_cloud_resources():
    tpl_path = Path(ROOT_DIR) / "aws" / "template.yaml"
    assert tpl_path.exists()
    data = yaml.load(tpl_path.read_text(encoding="utf-8"), Loader=_CfnYamlLoader)

    assert data["Transform"] == "AWS::Serverless-2016-10-31"
    assert data["Parameters"]["EnablePaidAddons"]["Default"] == "false"
    assert "CreatePaidAddons" in data["Conditions"]

    resources = data["Resources"]
    ddb_tables = {
        name: res["Properties"]
        for name, res in resources.items()
        if res.get("Type") == "AWS::DynamoDB::Table"
    }
    assert len(ddb_tables) == 11

    # Verify every Person B table in tables.py is declared with matching keys, PITR, KMS, Streams, and TTL
    declared_by_base: dict[str, dict] = {}
    for props in ddb_tables.values():
        tbl_sub = props["TableName"]["Sub"]
        assert tbl_sub.startswith("oh-${Stage}-")
        base_name = tbl_sub.replace("oh-${Stage}-", "", 1)
        declared_by_base[base_name] = props

        assert props["BillingMode"] == "PAY_PER_REQUEST"
        assert props["PointInTimeRecoverySpecification"]["PointInTimeRecoveryEnabled"] is True
        assert props["SSESpecification"]["SSEEnabled"] is True
        assert props["SSESpecification"]["SSEType"] == "KMS"
        assert props["StreamSpecification"]["StreamViewType"] == "NEW_AND_OLD_IMAGES"

    assert set(declared_by_base.keys()) == set(PERSON_B_TABLES.keys())

    for base_name, schema in PERSON_B_TABLES.items():
        props = declared_by_base[base_name]
        key_attrs = {k["KeyType"]: k["AttributeName"] for k in props["KeySchema"]}
        assert key_attrs["HASH"] == schema.pk_attr
        assert key_attrs["RANGE"] == schema.sk_attr
        if schema.ttl_attr:
            ttl_spec = props.get("TimeToLiveSpecification", {})
            assert ttl_spec.get("Enabled") is True
            assert ttl_spec.get("AttributeName") == schema.ttl_attr

    # Verify core Person B cloud resources exist
    assert "OfficeHubDataKey" in resources
    assert "OfficeHubWebhookSecret" in resources
    assert "OfficeHubEventBus" in resources
    assert "OrderConfirmedSubscriberFunction" in resources
    assert "OfficeHubAlertTopic" in resources
    assert "OfficeHubDataLakeBucket" in resources
    assert "OfficeHubGlueDatabase" in resources
    assert "OfficeHubAthenaWorkGroup" in resources
    assert resources["OfficeHubWebACL"]["Condition"] == "CreatePaidAddons"
    assert resources["OfficeHubOperationsDashboard"]["Condition"] == "CreatePaidAddons"


def test_aws_json_configs_waf_eventbridge_and_cloudwatch():
    eb_rule = json.loads((Path(ROOT_DIR) / "aws" / "eventbridge" / "order-confirmed-rule.json").read_text(encoding="utf-8"))
    assert eb_rule["EventBusName"] == "officehub-events"
    assert eb_rule["EventPattern"]["detail-type"] == ["officehub.order.confirmed"]

    waf_cfg = json.loads((Path(ROOT_DIR) / "aws" / "waf" / "web-acl.json").read_text(encoding="utf-8"))
    assert len(waf_cfg["Rules"]) == 3
    rule_names = [r["Name"] for r in waf_cfg["Rules"]]
    assert "FlashSaleRateLimitRule" in rule_names
    assert "AWSManagedRulesSQLiRuleSet" in rule_names

    cw_cfg = json.loads((Path(ROOT_DIR) / "aws" / "cloudwatch" / "dashboard.json").read_text(encoding="utf-8"))
    assert cw_cfg["DashboardName"] == "OfficeHub-Operations"
    assert len(cw_cfg["widgets"]) == 6


def test_athena_ddl_and_all_4_sample_queries_execute_cleanly_on_local_db(eventbridge_env):
    db, _ = eventbridge_env

    ddl = (Path(ROOT_DIR) / "aws" / "athena" / "create_tables.sql").read_text(encoding="utf-8")
    for col in ("order_id", "shop_id", "company_id", "total_amount", "commission_amount", "created_date", "status"):
        assert col in ddl

    sql_text = (Path(ROOT_DIR) / "aws" / "athena" / "sample_queries.sql").read_text(encoding="utf-8")
    # Strip SQL line comments and split into individual SELECT statements
    no_comments = "\n".join(line for line in sql_text.splitlines() if not line.strip().startswith("--"))
    statements = [s.strip() for s in re.split(r";\s*", no_comments) if s.strip()]
    assert len(statements) == 4

    for stmt in statements:
        rows = db.execute_readonly_sql(stmt)
        assert len(rows) >= 1


def test_contract_c3_eventbridge_order_confirmed_subscriber_and_idempotency(eventbridge_env):
    db, _ = eventbridge_env

    # COMP-002 starts at 450 pts (SILVER). A 60,000,000 VND order adds +600 pts -> 1,050 pts (GOLD)
    evt = OrderConfirmedEvent(
        order_id="O-20261213-0099",
        company_id="COMP-002",
        shop_ids=["SHOP-ANPHAT", "SHOP-MINHLONG"],
        total_amount=60_000_000,
        payment_method="VIETQR",
    )
    pub = publish_event("officehub.order.confirmed", evt.model_dump())
    assert pub["mode"] == "local"
    assert pub["handlersInvoked"] == 1
    res = pub["results"][0]
    assert res["loyalty"]["membershipTier"] == "GOLD"
    assert res["loyalty"]["totalPoints"] == 1_050
    assert res["cdp"]["recorded"] is True
    assert res["parquetRowsSynced"] == 2
    assert res["sns"]["snsStatus"] == "LOCAL_SIMULATED"

    # Replay same EventBridge event -> idempotent, points stay 1,050 and CDP not duplicated
    publish_event("officehub.order.confirmed", evt.model_dump())
    w2 = db.get_item("Customer_Wallets", "COMP#COMP-002", "WALLET")
    assert w2["reward_points"] == 1_050
    assert len(db.query("Customer_Behavior_Events", "COMP#COMP-002", sk_prefix="EVT#")) == 1

    # Local Athena SQL immediately sees newly confirmed order revenue
    totals = db.execute_readonly_sql(
        "SELECT SUM(total_amount) AS total_rev FROM parquet_orders WHERE order_id LIKE 'O-20261213-0099%'"
    )
    assert totals[0]["total_rev"] == 60_000_000

    # AWS Lambda entrypoint handler works cleanly with EventBridge event envelope
    lambda_res = lambda_handler(
        {
            "source": "officehub.marketplace",
            "detail-type": "officehub.order.confirmed",
            "detail": {
                "order_id": "O-20261213-0100",
                "company_id": "COMP-001",
                "shop_ids": ["SHOP-HOANGGIA"],
                "total_amount": 10_000_000,
                "payment_method": "NET_30",
            },
        },
        None,
    )
    assert lambda_res["loyalty"]["pointsEarned"] == 100
    assert lambda_res["cdp"]["recorded"] is True
