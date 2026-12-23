def optimize_context(items,budget):
    out=[];used=0
    for item in sorted(items,key=lambda x:(x.get('importance',0),x.get('relevance',0),x.get('recency',0)),reverse=True):
        size=int(item.get('tokens',1))
        if size>0 and used+size<=budget:out.append(item);used+=size
    return tuple(out)
