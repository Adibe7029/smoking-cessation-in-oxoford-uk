// power_query.m - CSV fallback (use this if you do not have MySQL). One query per table.
// Set the parameter  ProjectPath  to your local folder, e.g. "C:\portfolio\stop-smoking\"
// Disable "Include in report refresh" on none; set the numeric columns as Whole Number.

// ---- dim_geography
let
    Source = Csv.Document(File.Contents(ProjectPath & "data\processed\dim_geography.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"geo_key", Int64.Type}, {"org_code", type text}, {"org_name", type text},
                                                 {"org_type", type text}, {"region_code", type text}, {"region_name", type text}, {"peer_group", type text}})
in Typed

// ---- fact_outcomes
let
    Source = Csv.Document(File.Contents(ProjectPath & "data\processed\fact_outcomes.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    Typed = Table.TransformColumnTypes(Promoted, {{"fact_id", Int64.Type}, {"quarter", Int64.Type}, {"geo_key", Int64.Type},
        {"sex", type text}, {"category_key", Int64.Type}, {"total_referred", Int64.Type}, {"recipients", Int64.Type},
        {"set_quit_date", Int64.Type}, {"quit", Int64.Type}, {"not_quit", Int64.Type}, {"not_known", Int64.Type},
        {"quit_co", Int64.Type}, {"unengaged_quit", Int64.Type}}),
    DropEmptyCols = Table.RemoveColumns(Typed, {"recipients", "unengaged_quit"})   // >99% blank in the source
in DropEmptyCols

// ---- dim_category, dim_quarter, fact_finance: same pattern (Csv.Document > PromoteHeaders > TransformColumnTypes)

// ---- MySQL alternative (Get Data > MySQL database, server + database "stop_smoking", Import mode)
// = MySQL.Database("localhost", "stop_smoking"){[Schema="stop_smoking", Item="fact_outcomes"]}[Data]
