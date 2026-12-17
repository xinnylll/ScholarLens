# ScholarLens demonstration

Edited desktop capture. The three interactive studies replay saved model outputs. Chapters 07, 08, 12 and 13 use screen captures of separate live browser tests. Provider waits are shortened. Narration uses Windows Zira speech synthesis.

## 00:00  ScholarLens   /   Interactive replay

How can we tell which collaborations connect institutions? Scholar Lens lets us ask that question, inspect the evidence, and change the view without changing the data.

## 00:11  01   /   Scope and provenance

These recorded studies came from real model calls. Our Open Alex snapshot contains twenty six hundred and one journal articles, from twenty nineteen through twenty twenty four. The source panel documents the filters.

## 00:27  02   /   Annual collaboration share

Here, each point is the share of articles reporting at least two institutions. In twenty twenty, that's two hundred and seventy seven out of three hundred and eighty six. Missing affiliations can reduce that estimate.

## 00:42  03   /   From a question to executable code

The planner checks the catalog. The analyst writes read only SQL. A visualization agent writes JavaScript. We test the result in an isolated browser before a reviewer checks the evidence. The queries and rendering code are available here.

## 00:59  04   /   Direct collaborators

The follow up ranks authors by paper count across the selected years. The force layout keeps all forty two authors, even the four who have no ties in this group. Hovering reveals a local neighborhood.

## 01:13  05   /   Recompute on selection

Watch the link count as I remove twenty twenty four. The same query now returns a hundred and one links instead of a hundred and four. This update needs no additional model call.

## 01:26  06   /   Inspect a collaboration

Back in the six year network, I can select a weighted link and open its evidence. These sixteen works support the connection between Huamin Qu and Yong Wang.

## 01:36  07   /   Recorded browser run   •   Wait shortened

I asked for the publications behind the selected link and their annual counts. The first rendering failed a browser check. The agent generated a revision. The resulting bars and paper list agree with a separate calculation.

## 01:52  08   /   Recorded linked update

Choosing a different pair reruns the saved analysis. This time there are twelve shared articles. The earlier result stays in the version history.

## 02:02  09   /   Hierarchical edge bundling

Now we keep all the same authors and links. The circular layout groups authors by their most frequent institution. Moving the slider blends straight links into curves routed through shared ancestors.

## 02:15  10   /   Compare on identical data

On the left, direct neighbors are easy to inspect. On the right, authors from the same institution sit together. Select an author in either panel to locate the same person in both.

## 02:28  11   /   Reading the structure

Ten pairs share a primary institution. Ninety four cross groups. Bundling makes shared routes visible, but overlapping strokes can obscure individual weights. Return to the force view or open the records for exact counts.

## 02:45  12   /   Additional browser run   •   Wait shortened

After freezing the implementation, I asked for a symmetric matrix, ordered by institution. The model reused the data. Its two hundred and eight cells represent one hundred and four undirected links, shown in both directions.

## 03:01  13   /   Additional browser run   •   Wait shortened

A different question changes the query. Among twenty twenty four articles with five or more authors and a known topic, the leading topic has a hundred and seven papers. We independently verified the five counts and citation means.

## 03:17  14   /   Export and verify offline

Finally, the export contains the data, generated code, and libraries. Here is the downloaded file running offline. We can still inspect and select marks. New language requests need the local server and a configured model.
