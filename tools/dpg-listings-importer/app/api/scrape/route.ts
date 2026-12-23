import { NextRequest, NextResponse } from "next/server";
import { load } from "cheerio";

export const runtime = "nodejs";
export const maxDuration = 60;

type Listing = {
  url: string; title: string; description: string; price: string;
  address: string; city: string; propertyType: string; status: string;
  bedrooms: string; bathrooms: string; garages: string; floorSize: string;
  erfSize: string; images: string[]; reference: string;
  suburb: string; province: string; country: string; currency: string;
  latitude: string; longitude: string; agentName: string; agentPhone: string;
  agentUrl: string; listingId: string; branchId: string; features: string[];
  datePosted: string; dateModified: string;

