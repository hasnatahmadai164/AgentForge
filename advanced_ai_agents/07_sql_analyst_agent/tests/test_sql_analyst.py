from fastapi.testclient import TestClient
from sql_analyst import SqlAnalyst, create_demo_db, extract_sql
from sql_analyst_api import app, get_analyst

from agentforge.llm.fake import FakeChatModel


def sql(q):
    return f"```sql\n{q}\n```"


def make(tmp_path, replies, **kw):
    return SqlAnalyst(FakeChatModel.scripted(replies), create_demo_db(tmp_path / "d.db"), **kw)


def test_extract_sql_variants():
    assert extract_sql(sql("select 1")) == "select 1"
    assert extract_sql("select 2") == "select 2"
    assert extract_sql("```\nselect 3\n```") == "select 3"


def test_happy_path(tmp_path):
    q = "select category, sum(p.price * s.quantity) as revenue from sales s join products p on p.id = s.product_id group by category order by revenue desc"
    analyst = make(tmp_path, [sql(q), "Electronics earned the most."])
    out = analyst.ask("which category earns the most revenue?")
    assert out["attempts"] == 1 and out["columns"] == ["category", "revenue"]
    assert out["rows"][0][0] == "electronics" and out["answer"].startswith("Electronics")


def test_schema_is_in_the_first_prompt(tmp_path):
    analyst = make(tmp_path, [sql("select 1"), "one"])
    analyst.ask("anything about products")
    assert "create table products" in str(analyst.llm.calls[0][-1].content).lower()


def test_sql_error_is_repaired(tmp_path):
    analyst = make(
        tmp_path,
        [
            sql("select cost from products"),
            sql("select name from products where price > 500 order by name"),
            "Laptop and Phone.",
        ],
    )
    out = analyst.ask("which products cost more than 500?")
    assert out["attempts"] == 2 and [r[0] for r in out["rows"]] == ["Laptop", "Phone"]
    assert "no such column" in str(analyst.llm.calls[1][-1].content)


def test_destructive_sql_is_refused_and_repaired(tmp_path):
    analyst = make(tmp_path, [sql("delete from sales"), sql("select count(*) from sales"), "There are 7 sales."])
    out = analyst.ask("clean up the sales table please")
    assert out["attempts"] == 2 and out["rows"] == [[7]]
    assert "only select" in str(analyst.llm.calls[1][-1].content)


def test_gives_up_after_max_attempts(tmp_path):
    analyst = make(tmp_path, [sql("select nope from nowhere")], max_attempts=2)
    out = analyst.ask("something impossible to answer")
    assert out["attempts"] == 2 and out["rows"] == [] and "could not produce" in out["answer"]


def test_row_cap(tmp_path):
    analyst = make(tmp_path, [sql("select id from sales"), "many rows"], max_rows=3)
    assert len(analyst.ask("list every sale id")["rows"]) == 3


def test_api(tmp_path):
    analyst = make(tmp_path, [sql("select count(*) as n from products"), "Four products."])
    app.dependency_overrides[get_analyst] = lambda: analyst
    client = TestClient(app)
    assert client.post("/analyst/ask", json={"question": "how many products are there?"}).json()["rows"] == [[4]]
    assert "create table sales" in client.get("/analyst/schema").json()["schema"].lower()
    app.dependency_overrides.clear()
