import pandas as pd

from io import BytesIO
from datetime import datetime

from agents.agent_tools import (
    dataset_overview,
    missing_analysis
)

from tools.data_analysis import (
    numerical_analysis,
    categorical_analysis,
    detect_outliers,
    skewness_analysis,
    correlation_analysis,
    business_kpis,
    get_numeric_data
)


# Function 1: Prepare report tables
def prepare_report_data(df):

    kpis = business_kpis(df)

    kpi_table = pd.DataFrame(
        list(kpis.items()),
        columns=["Business KPI", "Value"]
    )

    numerical = numerical_analysis(df)

    if not numerical.empty:

        numerical = numerical.rename_axis(
            "Variable"
        ).reset_index()

    correlation = correlation_analysis(df)

    if not correlation.empty:

        correlation = correlation.rename_axis(
            "Variable"
        ).reset_index()

    from tools.business_dashboard import prepare, performance
    business = {}
    frame = prepare(df)
    if frame is not None:
        customer = "customer_id" if "customer_id" in frame else "customer_name"
        for key, title in (("category", "Category performance"), ("city", "City performance"),
                           (customer, "Top customers by sales")):
            if key not in frame:
                continue
            table = performance(frame, key)
            if key == customer:
                table = table.dropna(subset=["sales"]).head(10)
            business[title] = table.rename(columns={
                "Group": key.replace("_", " ").title(), "sales": "Sales",
                "profit": "Profit", "margin": "Margin (%)", "pairs": "Paired rows"})
    return {
        **business,
        "Dataset Overview": dataset_overview(df),

        "Business KPIs": kpi_table,

        "Missing Values": missing_analysis(df),

        "Numerical Statistics": numerical,

        "Categorical Analysis": categorical_analysis(df),

        "Outlier Analysis": detect_outliers(df),

        "Skewness": skewness_analysis(df),

        "Correlation": correlation
    }


# Function 2: Generate Excel report
def generate_excel_report(
    df,
    dataset_name="Dataset",
    cleaned=False,
    details=None
):

    output = BytesIO()

    report_data = prepare_report_data(df)

    with pd.ExcelWriter(

        output,

        engine="xlsxwriter",

        engine_kwargs={
            "options": {
                "strings_to_formulas": False,
                "strings_to_urls": False
            }
        }

    ) as writer:

        workbook = writer.book

        # Title format
        title_format = workbook.add_format({

            "bold": True,
            "font_size": 18,
            "font_color": "#FFFFFF",
            "bg_color": "#17365D",
            "align": "center",
            "valign": "vcenter"
        })

        # Header format
        header_format = workbook.add_format({

            "bold": True,
            "font_color": "#FFFFFF",
            "bg_color": "#007F86",
            "border": 1,
            "align": "center",
            "valign": "vcenter"
        })

        # Numerical format
        number_format = workbook.add_format({

            "num_format": "#,##0.00"
        })

        # Highlight format
        warning_format = workbook.add_format({

            "bg_color": "#FCE8E6",
            "font_color": "#B91C1C"
        })

        # Add report information
        info = pd.DataFrame({

            "Parameter": [
                "Dataset",
                "Generated On",
                "Dataset Status",
                "Total Rows",
                "Total Columns"
            ],

            "Value": [
                dataset_name,
                datetime.now().strftime(
                    "%d-%m-%Y %H:%M"
                ),
                "Cleaned" if cleaned else "Original",
                len(df),
                df.shape[1]
            ]
        })

        if details:
            extra = pd.DataFrame(list(details.items()), columns=["Parameter", "Value"])
            info = pd.concat([info, extra], ignore_index=True)
        all_sheets = {

            "Report Information": info,

            **report_data,

            "Dataset": df
        }

        # Create worksheets
        for sheet_name, table in all_sheets.items():

            if table.empty:

                table = pd.DataFrame({
                    "Information": [
                        "No applicable data available."
                    ]
                })

            table.to_excel(

                writer,

                sheet_name=sheet_name,

                index=False,

                startrow=3,

                header=False
            )

            worksheet = writer.sheets[sheet_name]

            worksheet.hide_gridlines(2)

            # Worksheet title
            worksheet.merge_range(
                0,
                0,
                0,
                max(len(table.columns) - 1, 3),
                f"DataPilot AI - {sheet_name}",
                title_format
            )

            worksheet.set_row(0, 35)

            worksheet.set_row(2, 24)

            # Format column headers
            for index, column in enumerate(
                table.columns
            ):

                worksheet.write(
                    2,
                    index,
                    str(column),
                    header_format
                )

                width = max(

                    len(str(column)) + 5,

                    18
                )

                width = min(width, 40)

                if pd.api.types.is_numeric_dtype(
                    table[column]
                ):

                    worksheet.set_column(
                        index,
                        index,
                        width,
                        number_format
                    )

                else:

                    worksheet.set_column(
                        index,
                        index,
                        width
                    )

            if sheet_name == "Report Information":
                worksheet.set_column("A:A", 34)
                worksheet.set_column("B:B", 86, workbook.add_format({"text_wrap": True}))
                for pos, value in enumerate(table["Value"], 3):
                    worksheet.set_row(pos, min(405, 18 * (1 + len(str(value)) // 70 + str(value).count("\n"))))

            worksheet.freeze_panes(3, 0)

            worksheet.autofilter(
                2,
                0,
                len(table) + 2,
                len(table.columns) - 1
            )

            # Missing values highlighting
            if (
                sheet_name == "Missing Values"
                and "Missing Values" in table.columns
            ):

                worksheet.conditional_format(

                    3, 1,
                    len(table) + 2, 1,

                    {
                        "type": "cell",
                        "criteria": ">",
                        "value": 0,
                        "format": warning_format
                    }
                )

            # Correlation heatmap
            if (
                sheet_name == "Correlation"
                and len(table.columns) > 1
            ):

                worksheet.conditional_format(

                    3, 1,

                    len(table) + 2,

                    len(table.columns) - 1,

                    {
                        "type": "3_color_scale",
                        "min_type": "num",
                        "min_value": -1,
                        "min_color": "#DC2626",
                        "mid_type": "num",
                        "mid_value": 0,
                        "mid_color": "#FFFFFF",
                        "max_type": "num",
                        "max_value": 1,
                        "max_color": "#16A34A"
                    }
                )

        # Generate Excel charts
        data = df.copy()

        data.columns = [
            str(col).strip().lower()
            for col in data.columns
        ]

        if (
            not data.columns.duplicated().any()
            and "category" in data.columns
            and "sales" in data.columns
            and pd.api.types.is_numeric_dtype(
                data["sales"]
            )
        ):

            chart_data = (
                data.groupby(
                    "category",
                    dropna=False,
                    observed=True
                )["sales"]
                .sum(min_count=1)
                .reset_index()
                .sort_values(
                    "sales",
                    ascending=False
                )
            )

            chart_data.to_excel(
                writer,
                sheet_name="Charts",
                index=False
            )

            worksheet = writer.sheets["Charts"]

            worksheet.set_column("A:B", 25)

            worksheet.hide_gridlines(2)

            chart = workbook.add_chart({
                "type": "column"
            })

            chart.add_series({

                "name": "Total Sales",

                "categories": [
                    "Charts",
                    1, 0,
                    len(chart_data), 0
                ],

                "values": [
                    "Charts",
                    1, 1,
                    len(chart_data), 1
                ],

                "fill": {
                    "color": "#007F86"
                },

                "data_labels": {
                    "value": True
                }
            })

            chart.set_title({
                "name": "Total Sales by Category"
            })

            chart.set_x_axis({
                "name": "Category"
            })

            chart.set_y_axis({
                "name": "Total Sales"
            })

            chart.set_legend({
                "none": True
            })

            chart.set_size({
                "width": 720,
                "height": 400
            })

            worksheet.insert_chart(
                "D3",
                chart
            )

    return output.getvalue()

from reportlab.lib import colors

from reportlab.lib.pagesizes import (
    A4,
    landscape
)

from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle
)

from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Image
)

from matplotlib.figure import Figure

from xml.sax.saxutils import escape


# Function 3: Format PDF values
def format_pdf_value(value):

    if pd.isna(value):

        return "-"

    if isinstance(value, float):

        return f"{value:,.2f}"

    return str(value)


# Function 4: Generate PDF report
def generate_pdf_report(
    df,
    dataset_name="Dataset",
    cleaned=False,
    details=None
):

    buffer = BytesIO()

    document = SimpleDocTemplate(

        buffer,

        pagesize=landscape(A4),

        rightMargin=35,
        leftMargin=35,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(

        "ReportTitle",

        parent=styles["Title"],

        fontSize=24,

        leading=30,

        textColor=colors.HexColor("#17365D"),

        spaceAfter=18
    )

    heading_style = ParagraphStyle(

        "ReportHeading",

        parent=styles["Heading2"],

        fontSize=15,

        textColor=colors.HexColor("#007F86"),

        spaceBefore=12,

        spaceAfter=10
    )

    cell_style = ParagraphStyle(

        "TableCell",

        parent=styles["BodyText"],

        fontSize=8,

        leading=10,

        wordWrap="CJK"
    )

    header_style = ParagraphStyle(

        "TableHeader",

        parent=cell_style,

        fontName="Helvetica-Bold",

        textColor=colors.white
    )

    elements = []

    report_data = prepare_report_data(df)

    # Report title
    elements.append(

        Paragraph(
            "DataPilot AI",
            title_style
        )
    )

    elements.append(

        Paragraph(
            "Automated Business Analysis Report",
            heading_style
        )
    )

    elements.append(

        Paragraph(
            f"Dataset: {escape(str(dataset_name))}",
            styles["Normal"]
        )
    )

    elements.append(

        Paragraph(
            "Generated on: "
            + datetime.now().strftime(
                "%d-%m-%Y %H:%M"
            ),
            styles["Normal"]
        )
    )

    status = "Cleaned" if cleaned else "Original"

    elements.append(

        Paragraph(
            f"Dataset status: {status}",
            styles["Normal"]
        )
    )

    elements.append(Spacer(1, 15))

    if cleaned:

        elements.append(

            Paragraph(
                "Results may include imputed values "
                "from the selected cleaning operations.",
                styles["Italic"]
            )
        )

    # Nested function for tables
    def add_table(title, table):

        elements.append(
            Paragraph(title, heading_style)
        )

        if table.empty:

            elements.append(
                Paragraph(
                    "No applicable data available.",
                    styles["Normal"]
                )
            )

            return

        # Split wide tables into readable sections
        columns = list(table.columns)

        groups = [columns]

        if len(columns) > 7:

            groups = [

                [columns[0]] + columns[i:i + 6]

                for i in range(
                    1, len(columns), 6
                )
            ]

        for group in groups:

            subset = table[group].head(20)

            table_data = [

                [
                    Paragraph(
                        escape(str(col)),
                        header_style
                    )

                    for col in subset.columns
                ]
            ]

            for row in subset.itertuples(
                index=False,
                name=None
            ):

                table_data.append([

                    Paragraph(
                        escape(
                            format_pdf_value(value)[:100]
                        ),
                        cell_style
                    )

                    for value in row
                ])

            column_width = (
                document.width / len(group)
            )

            pdf_table = Table(

                table_data,

                colWidths=[
                    column_width
                ] * len(group),

                repeatRows=1
            )

            pdf_table.setStyle(

                TableStyle([

                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, 0),
                        colors.HexColor("#17365D")
                    ),

                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [
                            colors.white,
                            colors.HexColor("#EDF4FA")
                        ]
                    ),

                    (
                        "GRID",
                        (0, 0),
                        (-1, -1),
                        0.4,
                        colors.HexColor("#CBD5E1")
                    ),

                    (
                        "VALIGN",
                        (0, 0),
                        (-1, -1),
                        "MIDDLE"
                    ),

                    (
                        "TOPPADDING",
                        (0, 0),
                        (-1, -1),
                        6
                    ),

                    (
                        "BOTTOMPADDING",
                        (0, 0),
                        (-1, -1),
                        6
                    )
                ])
            )

            elements.append(pdf_table)

            elements.append(Spacer(1, 12))

        if len(table) > 20:

            elements.append(
                Paragraph(
                    "Showing the first 20 rows. "
                    "See the Excel report for full details.",
                    styles["Italic"]
                )
            )

    if details:
        for key, value in details.items():
            elements.append(Paragraph(
                f"<b>{escape(key)}</b> &nbsp; " + escape(str(value)).replace("\n", "<br/>"),
                styles["Normal"]))
        elements.append(Spacer(1, 12))

    # Section 1
    add_table(
        "1. Dataset Overview",
        report_data["Dataset Overview"]
    )

    add_table(
        "2. Business KPIs",
        report_data["Business KPIs"]
    )

    elements.append(PageBreak())

    for title in ("Category performance", "City performance", "Top customers by sales"):
        if title in report_data:
            add_table(title, report_data[title])
    if "Category performance" in report_data or "City performance" in report_data or "Top customers by sales" in report_data:
        elements.append(PageBreak())

    # Section 2
    add_table(
        "3. Missing Value Analysis",
        report_data["Missing Values"]
    )

    add_table(
        "4. Outlier Analysis",
        report_data["Outlier Analysis"]
    )

    elements.append(PageBreak())

    # Section 3
    add_table(
        "5. Numerical Statistics",
        report_data["Numerical Statistics"]
    )

    add_table(
        "6. Skewness Analysis",
        report_data["Skewness"]
    )

    elements.append(PageBreak())

    # Section 4
    add_table(
        "7. Categorical Analysis",
        report_data["Categorical Analysis"]
    )

    add_table(
        "8. Correlation Analysis",
        report_data["Correlation"]
    )

    # Section 5: Visualisation
    numeric_df = get_numeric_data(df)

    if not numeric_df.empty:

        column = numeric_df.columns[0]

        values = numeric_df[column].dropna()

        if not values.empty:

            elements.append(PageBreak())

            elements.append(
                Paragraph(
                    "9. Distribution Analysis",
                    heading_style
                )
            )

            figure = Figure(
                figsize=(10, 5)
            )

            ax = figure.subplots()

            ax.hist(
                values,
                bins=15,
                color="#007F86",
                edgecolor="white"
            )

            ax.set_title(
                f"Distribution of {column}",
                fontsize=16
            )

            ax.set_xlabel(str(column))

            ax.set_ylabel("Frequency")

            ax.grid(
                axis="y",
                alpha=0.2
            )

            figure.tight_layout()

            image_buffer = BytesIO()

            figure.savefig(
                image_buffer,
                format="png",
                dpi=150
            )

            image_buffer.seek(0)

            elements.append(

                Image(
                    image_buffer,
                    width=650,
                    height=325
                )
            )

    # Footer
    def add_footer(canvas, doc):

        canvas.saveState()

        canvas.setFont(
            "Helvetica",
            9
        )

        canvas.setFillColor(
            colors.HexColor("#64748B")
        )

        canvas.drawString(
            35,
            20,
            "DataPilot AI | Automated Report"
        )

        canvas.drawRightString(
            landscape(A4)[0] - 35,
            20,
            f"Page {doc.page}"
        )

        canvas.restoreState()

    document.build(

        elements,

        onFirstPage=add_footer,

        onLaterPages=add_footer
    )

    return buffer.getvalue()