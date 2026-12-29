import argparse
import sys
import logging
from uuid import UUID
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.resource_embedding_service import embed_all_resources, embed_resources
from app.config import settings

# Configure logging for script output
logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger(__name__)

def main():
    parser = argparse.ArgumentParser(description="Generate and store vector embeddings for resources.")
    parser.add_argument("--all", action="store_true", help="Embed all resources")
    parser.add_argument("--resource-id", type=str, help="UUID of a specific resource to embed")
    parser.add_argument("--force", action="store_true", help="Force generation even if embedding exists and is up to date")
    
    args = parser.parse_args()
    
    # Embeddings run locally.
        
    if not args.all and not args.resource_id:
        logger.error("Error: Must specify either --all or --resource-id <uuid>")
        parser.print_help()
        sys.exit(1)
        
    # Get DB session
    db_gen = get_db()
    db = next(db_gen)
    
    try:
        if args.all:
            logger.info("Starting embedding for all resources...")
            count = embed_all_resources(db, force=args.force)
            logger.info(f"Successfully embedded {count} resources.")
        elif args.resource_id:
            try:
                resource_uuid = UUID(args.resource_id)
            except ValueError:
                logger.error(f"Error: Invalid UUID format: {args.resource_id}")
                sys.exit(1)
                
            logger.info(f"Starting embedding for resource {resource_uuid}...")
            count = embed_resources(db, [resource_uuid], force=args.force)
            logger.info(f"Successfully embedded {count} resources.")
            
    except Exception as e:
        logger.error(f"An error occurred during embedding: {str(e)}")
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    main()
