# Product recommendation system in an online store: summary

1. Shoppers of an online grocery store need to decide what else to add to their basket and what to cook with it, which today is solved by showing every customer the same most popular products.
2. We used 3.42 million orders (206,000 users, 49,700 products) from the Instacart Market Basket dataset and 66,765 filtered Food.com recipes; the co-purchase model learns only from earlier orders, while the ranker was trained, validated and tested on three separate sets of 12,000, 2,000 and 3,000 last-order baskets (about 71%, 12% and 17%).
3. We chose a hybrid of co-purchase KNN, pretrained text embeddings and recipe matching, ranked by a LightGBM LambdaRank model, because each source alone is weaker (Precision@5 of 0.069 for KNN and 0.004 for embeddings) and the ranker learns which source to trust for a given basket.
4. Our system reaches Precision@5 = 0.081, compared with 0.060 for the baseline (recommending the most popular products), measured on 3,000 baskets the model had not seen.
5. The main limitation is that the model sees only the current basket and not the customer's history, so for baskets of one or two items it mostly repeats popular products, and on average it hits about 0.4 of five recommended products.
