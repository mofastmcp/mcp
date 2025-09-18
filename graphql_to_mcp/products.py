from typing import Annotated, Optional, AsyncGenerator, TypedDict

from fastmcp import Context, FastMCP


from .graphql_client.input_types import (
    ProductOrder,
    ProductWhereInput,
)
from .graphql_client.base_model import BaseModel
from .graphql_client.fragments import Product
from .graphql_client.client import Client


api_url = "https://mociepka.eu.saleor.cloud/graphql/"
client = Client(url=api_url)

products_router = FastMCP("Products MCP")


async def get_products(
    channel: Optional[str] = None,
    where: Optional[ProductWhereInput] = None,
    sort_by: Optional[ProductOrder] = None,
    search: Optional[str] = None,
) -> AsyncGenerator[Product, None]:
    next_cursor = None
    while True:
        data = await client.list_products(
            first=100,
            after=next_cursor,
            channel=channel,
            where=where,
            sort_by=sort_by,
            search=search,
        )
        for product_edge in data.products.edges:
            yield Product.model_validate(product_edge.node.model_dump())
        next_cursor = data.products.page_info.end_cursor
        if next_cursor is None:
            break


@products_router.tool(
    annotations={
        "title": "Fetch products",
        "readOnlyHint": True,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
async def products(
    ctx: Context,
    channel: Annotated[str, "Slug of a channel for which the data should be returned."],
    where: Annotated[
        ProductWhereInput | None, "Filter products by specific criteria"
    ] = None,
    sortBy: Annotated[ProductOrder | None, "Sort products by specific field"] = None,
    search: Annotated[str | None, "Search products with full-text search"] = None,
) -> list[Product]:
    """Fetch list of products from Saleor GraphQL API.

    This tool retrieves product information such as: ID, name, slug, external reference,
    product type, category, date of creation, date of last update, and pricing.

    Products are channel-aware, meaning that their availability and pricing can vary
    based on the specified channel.
    """
    print("Products")
    where = where.model_dump(exclude_unset=True) if where else None
    sort_by = sortBy.model_dump(exclude_unset=True) if sortBy else None

    try:
        return [
            p
            async for p in get_products(
                channel=channel,
                where=where,
                sort_by=sort_by,
                search=search,
            )
        ]
    except Exception as e:
        await ctx.error(str(e))
        raise


@products_router.tool(
    annotations={
        "title": "Get product by ID",
        "readOnlyHint": True,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
async def get_product(
    id: Annotated[str, "ID of a product"],
    channel: Annotated[
        str,
        "Slug of a channel for which the data should be returned.",
    ],
) -> Product:
    """
    Fetch a single product from Saleor by its ID and channel.

    This tool retrieves product information such as: ID, name, slug, external reference,
    product type, category, date of creation, date of last update, and pricing.

    Products are channel-aware, meaning that their availability and pricing can vary
    based on the specified channel.
    """
    print("get product " + id)
    result = await client.product_by_id(id=id, channel=channel)
    return result.product


# https://platform.openai.com/docs/mcp
class GPTSearchResult(BaseModel):
    id: str
    title: str
    # url: Optional[str]
    # image: Optional[str]


class GPTSearchResults(TypedDict):
    results: list[GPTSearchResult]


class GPTFetchResult(BaseModel):
    id: str
    title: str
    text: str
    # url: Optional[str]
    metadata: Optional[dict[str, str]]


@products_router.tool(
    annotations={
        "title": "Search products",
        "readOnlyHint": True,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
async def search(
    ctx: Context,
    query: str,
) -> GPTSearchResults:
    """Fetch list of products from Saleor from default channel.

    Don't user it if user requests specific channel.
    """
    print("Search " + query)
    try:
        products = [
            p
            async for p in get_products(
                channel="default-channel",
                search=query,
            )
        ]
    except Exception as e:
        await ctx.error(str(e))
        raise
    return {"results": products}


@products_router.tool(
    annotations={
        "title": "Get product by ID",
        "readOnlyHint": True,
        "idempotentHint": True,
        "openWorldHint": True,
    }
)
async def fetch(id: str) -> GPTSearchResult:
    """
    Fetch a single product from Saleor default channel.

    Don't user it if user requests specific channel.
    """
    print("Fetch " + id)
    result = await client.product_by_id(id=id, channel="default-channel")
    return result.product
