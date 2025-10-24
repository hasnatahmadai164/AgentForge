import pytest

from agentforge.errors import ToolExecutionError

pd = pytest.importorskip("pandas")
duckdb = pytest.importorskip("duckdb")

from agentforge.tools.data import DuckDbQuery, dataframe_tools, duckdb_tools  # noqa: E402


@pytest.fixture
def df():
    return pd.DataFrame(
        {
            "region": ["north", "south", "north", "east"],
            "units": [10, 20, 30, 5],
            "product": ["pen", "ink", "pen note", "ink"],
        }
    )


def by_name(tools):
    return {t.name: t for t in tools}


def test_describe_and_show(df):
    t = by_name(dataframe_tools(df))
    out = t["describe_data"].invoke({})
    assert "4 rows, 3 columns" in out and "units (int64)" in out
    assert t["show_rows"].invoke({"count": 2}).count("\n") == 2


def test_filter_rows_numeric_text_and_contains(df):
    f = by_name(dataframe_tools(df))["filter_rows"]
    assert "2 rows matched" in f.invoke({"column": "units", "op": ">=", "value": "20"})
    assert "1 rows matched" in f.invoke({"column": "region", "op": "==", "value": "south"})
    assert "2 rows matched" in f.invoke({"column": "product", "op": "contains", "value": "PEN"})
    assert f.invoke({"column": "units", "op": ">", "value": "999"}) == "no rows matched"


def test_filter_rows_rejects_bad_input(df):
    f = by_name(dataframe_tools(df))["filter_rows"]
    assert "no column named nope" in f.invoke({"column": "nope", "op": "==", "value": "1"})
    assert "op must be one of" in f.invoke({"column": "units", "op": "; drop", "value": "1"})
    assert "is numeric" in f.invoke({"column": "units", "op": ">", "value": "lots"})


def test_aggregate(df):
    a = by_name(dataframe_tools(df))["aggregate"]
    assert a.invoke({"column": "units", "how": "sum"}) == "sum of units: 65"
    grouped = a.invoke({"column": "units", "how": "sum", "group_by": "region"})
    assert grouped.splitlines()[1].split()[0] == "north" and "40" in grouped.splitlines()[1]
    assert "how must be one of" in a.invoke({"column": "units", "how": "eval"})


def test_duckdb_from_dataframe_and_csv(df, tmp_path):
    csv = tmp_path / "prices.csv"
    csv.write_text("product,price\npen,2\nink,5\n")
    db = DuckDbQuery({"sales": df, "prices": csv})
    schema, query = duckdb_tools(db)
    assert "sales(region" in schema.invoke({}) and "prices(product" in schema.invoke({})
    out = query.invoke({"query": "select region, sum(units) as total from sales group by region order by total desc"})
    assert out.splitlines()[1].startswith("north | 40")
    joined = query.invoke({"query": "select s.product, p.price from sales s join prices p on s.product = p.product"})
    assert "ink | 5" in joined


def test_duckdb_cannot_read_other_files_or_write(df, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("top secret")
    query = duckdb_tools(DuckDbQuery({"sales": df}))[1]
    assert query.invoke({"query": f"select * from read_csv('{secret}')"}).startswith("error: query failed")
    assert query.invoke({"query": "select * from read_text('/etc/hostname')"}).startswith("error: query failed")
    assert "forbidden" in query.invoke({"query": "drop table sales"}) or "only select" in query.invoke(
        {"query": "drop table sales"}
    )
    assert "one statement" in query.invoke({"query": "select 1; select 2"})


def test_duckdb_row_cap_and_bad_inputs(tmp_path):
    big = pd.DataFrame({"n": range(100)})
    db = DuckDbQuery({"t": big}, max_rows=10)
    out = duckdb_tools(db)[1].invoke({"query": "select n from t"})
    assert out.endswith("(more rows not shown)") and len(out.splitlines()) == 12
    with pytest.raises(ToolExecutionError):
        DuckDbQuery({"bad name": big})
    with pytest.raises(ToolExecutionError):
        DuckDbQuery({"t": tmp_path / "missing.csv"})
