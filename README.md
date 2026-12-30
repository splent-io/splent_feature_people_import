# splent_feature_people_import

Opens many accounts at once from a list of people.

An administrator uploads an Excel or CSV file in `/admin/people-import`, or pastes the cells, and sees which accounts are new, which exist and which rows have to be corrected. Nothing is opened until they confirm. The file is not kept.

The first row names the columns. Email is needed, Name and Surname are not, and any other column is left out. `PEOPLE_IMPORT_COLUMNS` adds the names the product's lists use:

```toml
PEOPLE_IMPORT_COLUMNS = { "Correo US" = "email" }
```

The accounts have the role `user` and no password. Each person chooses theirs with the feature that resets passwords, or signs in through a provider.
